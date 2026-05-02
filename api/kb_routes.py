"""
知识库管理 API 路由
文档上传、列表、删除、切块查看
"""
import os
import uuid
import json
import shutil
from pathlib import Path
from typing import List
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from api.auth import get_current_user
from database.models import User, KnowledgeBase, KnowledgeBaseDocument, DocStatus
from database.mysql_client import get_mysql_client
from rag.loader import DocumentLoader

router = APIRouter()

UPLOAD_DIR = Path(__file__).parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def _get_db() -> Session:
    return get_mysql_client().get_session()


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """上传文档到知识库"""
    if not file.filename:
        raise HTTPException(400, "文件名不能为空")

    ext = Path(file.filename).suffix.lower()
    if ext not in ('.md', '.txt', '.pdf', '.docx'):
        raise HTTPException(400, f"不支持的文件格式: {ext}，支持: .md .txt .pdf .docx")

    # 保存文件
    safe_name = f"{uuid.uuid4().hex}_{file.filename}"
    file_path = UPLOAD_DIR / safe_name
    content = await file.read()
    file_path.write_bytes(content)

    # 确定文档类型
    doc_type_map = {'.md': 'md', '.txt': 'txt', '.pdf': 'pdf', '.docx': 'docx'}
    doc_type = doc_type_map.get(ext, 'txt')

    # 获取或创建知识库
    session = _get_db()
    try:
        kb = session.query(KnowledgeBase).filter(
            KnowledgeBase.created_by == current_user.id
        ).first()

        if not kb:
            kb = KnowledgeBase(
                name=f"{current_user.username}的知识库",
                description="默认知识库",
                milvus_collection="nianain_docs",
                created_by=current_user.id
            )
            session.add(kb)
            session.flush()

        # 创建文档记录
        doc = KnowledgeBaseDocument(
            kb_id=kb.id,
            title=file.filename,
            source="upload",
            doc_type=doc_type,
            file_path=str(file_path),
            file_size=len(content),
            status=DocStatus.PENDING
        )
        session.add(doc)
        session.commit()
        session.refresh(doc)

        # 异步处理文档（加载+分块+向量化）
        try:
            _process_document(doc, str(file_path))
            doc.status = DocStatus.COMPLETED
            session.commit()
        except Exception as e:
            doc.status = DocStatus.FAILED
            doc.error_message = str(e)
            session.commit()

        return {
            "id": doc.id,
            "title": doc.title,
            "doc_type": doc.doc_type,
            "file_size": doc.file_size,
            "status": doc.status.value,
            "chunk_count": doc.chunk_count,
            "created_at": doc.created_at.isoformat() if doc.created_at else None
        }
    finally:
        session.close()


@router.get("/documents")
async def list_documents(
    current_user: User = Depends(get_current_user)
):
    """获取当前用户的文档列表"""
    session = _get_db()
    try:
        kb = session.query(KnowledgeBase).filter(
            KnowledgeBase.created_by == current_user.id
        ).first()

        if not kb:
            return {"documents": [], "total": 0}

        docs = session.query(KnowledgeBaseDocument).filter(
            KnowledgeBaseDocument.kb_id == kb.id
        ).order_by(KnowledgeBaseDocument.created_at.desc()).all()

        return {
            "documents": [{
                "id": d.id,
                "title": d.title,
                "source": d.source,
                "doc_type": d.doc_type,
                "file_size": d.file_size,
                "status": d.status.value if d.status else None,
                "chunk_count": d.chunk_count,
                "created_at": d.created_at.isoformat() if d.created_at else None,
                "error_message": d.error_message
            } for d in docs],
            "total": len(docs)
        }
    finally:
        session.close()


@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: int,
    current_user: User = Depends(get_current_user)
):
    """删除文档"""
    session = _get_db()
    try:
        doc = session.query(KnowledgeBaseDocument).join(
            KnowledgeBase, KnowledgeBaseDocument.kb_id == KnowledgeBase.id
        ).filter(
            KnowledgeBaseDocument.id == doc_id,
            KnowledgeBase.created_by == current_user.id
        ).first()

        if not doc:
            raise HTTPException(404, "文档不存在")

        # 删除 Milvus 向量
        try:
            from database.milvus_client import get_milvus_client
            from core.config import settings
            milvus = get_milvus_client()
            deleted_count = milvus.delete_by_doc_id(settings.milvus_collection, doc.id)
            print(f"[KB] 从 Milvus 删除 {deleted_count} 条向量 (doc_id={doc.id})")
        except Exception as e:
            print(f"[KB] Milvus 删除失败: {e}")

        # 删除物理文件
        if doc.file_path and os.path.exists(doc.file_path):
            os.remove(doc.file_path)

        session.delete(doc)
        session.commit()
        return {"message": "删除成功"}
    finally:
        session.close()


@router.get("/documents/{doc_id}/chunks")
async def get_document_chunks(
    doc_id: int,
    current_user: User = Depends(get_current_user)
):
    """获取文档切块详情"""
    session = _get_db()
    try:
        from database.milvus_client import get_milvus_client
        from core.config import settings

        doc = session.query(KnowledgeBaseDocument).join(
            KnowledgeBase, KnowledgeBaseDocument.kb_id == KnowledgeBase.id
        ).filter(
            KnowledgeBaseDocument.id == doc_id,
            KnowledgeBase.created_by == current_user.id
        ).first()

        if not doc:
            raise HTTPException(404, "文档不存在")

        # 从 Milvus 查询切块
        try:
            milvus = get_milvus_client()
            results = milvus.query(
                collection_name=settings.milvus_collection,
                filter_expr=f'doc_id == {doc.id}',
                output_fields=["chunk_text", "parent_id", "parent_text", "doc_id", "metadata"],
                limit=500
            )

            # 按 parent_id 分组，去重父块和子块
            parent_groups = {}
            seen_children = set()
            for r in results:
                pid = r.get("parent_id", 0)
                if pid not in parent_groups:
                    parent_groups[pid] = {
                        "parent_id": pid,
                        "parent_text": str(r.get("parent_text", "")),
                        "children": []
                    }
                child_text = str(r.get("chunk_text", ""))
                child_key = f"{pid}:{child_text[:50]}"
                if child_key not in seen_children:
                    seen_children.add(child_key)
                    parent_groups[pid]["children"].append({
                        "text": child_text,
                        "length": len(child_text)
                    })

            # 按 parent_id 排序
            sorted_groups = sorted(parent_groups.values(), key=lambda x: x["parent_id"])
            total_children = sum(len(g["children"]) for g in sorted_groups)

            chunks = {
                "parent_blocks": sorted_groups,
                "total_parents": len(sorted_groups),
                "total_children": total_children
            }
        except Exception as e:
            chunks = {
                "parent_blocks": [],
                "total_parents": 0,
                "total_children": 0,
                "error": str(e)
            }

        return {
            "doc_id": doc.id,
            "title": doc.title,
            "chunk_count": doc.chunk_count,
            "chunks": chunks
        }
    finally:
        session.close()


def _process_document(doc: KnowledgeBaseDocument, file_path: str):
    """处理文档：加载、分块、向量化存储"""
    from datetime import datetime
    from rag.chunker import SemanticChunker
    from core.config import settings
    from database.milvus_client import get_milvus_client

    # 加载文档
    loader = DocumentLoader()
    documents = loader.load(file_path)

    # 分块
    chunker = SemanticChunker(
        child_chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        parent_chunk_size=settings.parent_chunk_size
    )
    all_chunks = []
    for doc_data in documents:
        chunks = chunker.chunk_text(doc_data["text"], metadata={
            "source": doc_data.get("source", file_path),
            "file_name": doc.title,
            "file_path": file_path
        })
        all_chunks.extend(chunks)

    if not all_chunks:
        raise ValueError("文档分块结果为空，请检查文档内容")

    # 向量化并存入 Milvus
    from sentence_transformers import SentenceTransformer
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(settings.embedding_model_path, device=device)

    texts = [c["chunk_text"] for c in all_chunks]
    embeddings = model.encode(texts, normalize_embeddings=True)

    milvus = get_milvus_client()
    # 确保 collection 存在
    milvus.create_collection_if_not_exists(
        settings.milvus_collection,
        dimension=len(embeddings[0]),
        description="NIANAIN RAG Knowledge Base"
    )

    entities = []
    for i, chunk in enumerate(all_chunks):
        entities.append({
            "parent_id": chunk.get("parent_id", 0),
            "doc_id": doc.id,
            "chunk_text": chunk["chunk_text"][:65535],
            "parent_text": chunk.get("parent_text", "")[:65535],
            "metadata": json.dumps(chunk.get("metadata", {}), ensure_ascii=False)[:4096],
            "child_vector": embeddings[i].tolist()
        })

    milvus.insert(settings.milvus_collection, entities)

    doc.chunk_count = len(all_chunks)
    doc.processed_at = datetime.now()
