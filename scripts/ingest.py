"""
数据入库脚本（与 API 路径一致）
将 data/ 目录下的文档递归扫描、父子块切分、向量化后存入 Milvus + MySQL
"""
import os
import sys
import json
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import settings
from database.milvus_client import get_milvus_client
from database.mysql_client import get_mysql_client
from database.models import KnowledgeBase, KnowledgeBaseDocument, DocStatus


def scan_documents(data_dir: Path) -> list:
    """递归扫描 data/ 下所有 .md 文件"""
    documents = []
    for md_file in sorted(data_dir.rglob("*.md")):
        rel = md_file.relative_to(data_dir)
        # 从目录名提取分类（如 "00_数据库" -> "数据库"）
        parts = rel.parts
        category = parts[0] if len(parts) > 1 else "未分类"
        # 去掉序号前缀： "00_数据库" -> "数据库"
        if "_" in category:
            category = category.split("_", 1)[1]

        try:
            content = md_file.read_text(encoding="utf-8-sig")  # 兼容 BOM
            if not content.strip():
                print(f"  [SKIP] 空文件: {rel}")
                continue
            documents.append({
                "path": str(md_file),
                "relative": str(rel),
                "filename": md_file.name,
                "category": category,
                "content": content,
                "size": len(content.encode("utf-8")),
            })
            print(f"  [OK] {rel} ({len(content):,} 字符, 分类: {category})")
        except Exception as e:
            print(f"  [ERROR] {rel}: {e}")
    return documents


def ensure_knowledge_base(session, user_id: int) -> KnowledgeBase:
    """获取或创建默认知识库"""
    kb = session.query(KnowledgeBase).filter(
        KnowledgeBase.created_by == user_id
    ).first()

    if kb:
        print(f"  [KB] 使用已有知识库: {kb.name} (id={kb.id})")
        return kb

    kb = KnowledgeBase(
        name="NIANAIN 知识库",
        description="AI 大模型技术学习与面试准备知识库",
        milvus_collection=settings.milvus_collection,
        config={
            "embedding_model": "BAAI/bge-m3",
            "chunk_size": settings.chunk_size,
            "parent_chunk_size": settings.parent_chunk_size,
            "chunk_overlap": settings.chunk_overlap,
        },
        created_by=user_id,
    )
    session.add(kb)
    session.flush()
    print(f"  [KB] 创建知识库: {kb.name} (id={kb.id})")
    return kb


def create_doc_record(session, kb: KnowledgeBase, doc_info: dict) -> KnowledgeBaseDocument:
    """在 MySQL 中创建文档记录"""
    doc = KnowledgeBaseDocument(
        kb_id=kb.id,
        title=doc_info["filename"],
        source=doc_info["relative"],
        doc_type="md",
        file_path=doc_info["path"],
        file_size=doc_info["size"],
        status=DocStatus.PROCESSING,
        doc_metadata={"category": doc_info["category"]},
    )
    session.add(doc)
    session.flush()
    return doc


def main():
    print("=" * 60)
    print("NIANAIN 数据入库脚本")
    print("=" * 60)

    # Step 1: 扫描文档
    data_dir = Path(__file__).parent.parent / "data"
    if not data_dir.exists():
        print(f"[ERROR] 数据目录不存在: {data_dir}")
        return 1

    print(f"\n[Step 1] 扫描 {data_dir} 下的 .md 文件...")
    documents = scan_documents(data_dir)
    if not documents:
        print("[ERROR] 没有找到可处理的文档")
        return 1
    print(f"[OK] 共找到 {len(documents)} 个文档")

    # Step 2: 获取管理员用户
    print("\n[Step 2] 连接数据库...")
    mysql = get_mysql_client()
    mysql.create_tables()
    session = mysql.get_session()

    try:
        from database.models import User, UserRole
        admin = session.query(User).filter(User.username == "admin").first()
        if not admin:
            # 创建默认管理员
            from api.auth import get_password_hash
            admin = User(
                username="admin",
                email="admin@nianain.com",
                password_hash=get_password_hash("admin123"),
                nickname="管理员",
                role=UserRole.ADMIN,
            )
            session.add(admin)
            session.flush()
            print(f"  [USER] 创建默认管理员 (id={admin.id})")
        else:
            if admin.role != UserRole.ADMIN:
                admin.role = UserRole.ADMIN
                session.flush()
                print(f"  [USER] 已将 {admin.username} 升级为管理员")
            print(f"  [USER] 使用管理员: {admin.username} (id={admin.id})")

        user_id = admin.id

        # Step 3: 确保知识库存在
        print("\n[Step 3] 准备知识库...")
        kb = ensure_knowledge_base(session, user_id)
        session.commit()

    except Exception as e:
        session.rollback()
        print(f"[ERROR] 数据库初始化失败: {e}")
        import traceback; traceback.print_exc()
        return 1
    finally:
        session.close()

    # Step 4: 分块 + 向量化 + 存入 Milvus
    print("\n[Step 4] 分块与向量化...")
    from rag.chunker import SemanticChunker
    from sentence_transformers import SentenceTransformer
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"  [Embedding] 设备: {device}")
    print(f"  [Embedding] 模型: {settings.embedding_model_path}")
    model = SentenceTransformer(settings.embedding_model_path, device=device)

    chunker = SemanticChunker(
        child_chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        parent_chunk_size=settings.parent_chunk_size,
    )

    milvus = get_milvus_client()
    milvus.create_collection_if_not_exists(
        settings.milvus_collection, dimension=1024,
        description="NIANAIN RAG Knowledge Base"
    )

    total_chunks = 0
    for idx, doc_info in enumerate(documents):
        print(f"\n  [{idx+1}/{len(documents)}] 处理: {doc_info['relative']}")

        # 创建 MySQL 文档记录
        session = mysql.get_session()
        try:
            kb = session.query(KnowledgeBase).filter(KnowledgeBase.created_by == user_id).first()
            doc_record = create_doc_record(session, kb, doc_info)
            session.commit()
            doc_id = doc_record.id
        except Exception as e:
            session.rollback()
            print(f"    [ERROR] MySQL 记录创建失败: {e}")
            continue
        finally:
            session.close()

        # 分块（与 API 路径一致）
        chunks = chunker.chunk_text(
            doc_info["content"],
            metadata={
                "source": doc_info["relative"],
                "file_name": doc_info["filename"],
                "file_path": doc_info["path"],
                "category": doc_info["category"],
            }
        )
        if not chunks:
            print(f"    [SKIP] 无有效块")
            continue

        # 向量化
        texts = [c["chunk_text"] for c in chunks]
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

        # 构造 Milvus 实体
        entities = []
        for i, chunk in enumerate(chunks):
            entities.append({
                "parent_id": chunk.get("parent_id", 0),
                "doc_id": doc_id,
                "chunk_text": chunk["chunk_text"][:65535],
                "parent_text": chunk.get("parent_text", "")[:65535],
                "metadata": json.dumps(chunk.get("metadata", {}), ensure_ascii=False)[:4096],
                "child_vector": embeddings[i].tolist(),
            })

        # 插入 Milvus
        milvus.insert(settings.milvus_collection, entities)
        total_chunks += len(chunks)

        # 更新 MySQL 文档状态
        session = mysql.get_session()
        try:
            doc = session.query(KnowledgeBaseDocument).get(doc_id)
            if doc:
                doc.status = DocStatus.COMPLETED
                doc.chunk_count = len(chunks)
                from datetime import datetime
                doc.processed_at = datetime.now()
            # 更新知识库统计
            kb = session.query(KnowledgeBase).get(kb.id)
            if kb:
                kb.doc_count = (kb.doc_count or 0) + 1
                kb.total_chunks = (kb.total_chunks or 0) + len(chunks)
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"    [WARN] 状态更新失败: {e}")
        finally:
            session.close()

        print(f"    [OK] {len(chunks)} 个块, doc_id={doc_id}")

    # 最终统计
    print("\n" + "=" * 60)
    print("数据入库完成！")
    print("=" * 60)
    print(f"  - 文档数: {len(documents)}")
    print(f"  - 总块数: {total_chunks}")
    print(f"  - 向量维度: 1024")
    print(f"  - 集合名称: {settings.milvus_collection}")

    # 验证 Milvus 数据
    collection = milvus.get_collection(settings.milvus_collection)
    collection.flush()
    print(f"  - Milvus 实体总数: {collection.num_entities}")

    milvus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
