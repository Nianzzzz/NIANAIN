"""
知识库管理 API 路由
文档上传、列表、删除、切块查看
"""
import os
import uuid
import json
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.auth import get_current_user
from database.models import User, KnowledgeBase, KnowledgeBaseDocument, DocStatus
from database.mysql_client import get_mysql_client
from rag.loader import DocumentLoader
from rag.chunker import get_chunker, get_available_strategies

router = APIRouter()


class ConfirmIngestRequest(BaseModel):
    temp_file: str
    file_name: str
    chunk_strategy: str = "naive"
    chunk_size: int = 640
    parent_chunk_size: int = 2048
    chunk_overlap: int = 150
    embedding_model: Optional[str] = None
    vl_model: Optional[str] = None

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
                "embedding_model": d.embedding_model,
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

        # 删除 Milvus 向量（仅对成功入库的文档执行）
        if doc.status == DocStatus.COMPLETED:
            try:
                from database.milvus_client import get_milvus_client
                from core.config import settings
                milvus = get_milvus_client()
                deleted_count = milvus.delete_by_doc_id(settings.milvus_collection, doc.id)
                print(f"[KB] 从 Milvus 删除 {deleted_count} 条向量 (doc_id={doc.id})")
            except Exception as e:
                print(f"[KB] Milvus 删除失败: {e}")

        # 删除物理文件
        if doc.file_path and os.path.isfile(doc.file_path):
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
    """获取文档切块详情（平铺列表，每个块完整内容）"""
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

        flat_chunks = []

        # 先尝试从 Milvus 查询切块
        try:
            milvus = get_milvus_client()
            results = milvus.query(
                collection_name=settings.milvus_collection,
                filter_expr=f'doc_id == {doc.id}',
                output_fields=["chunk_text", "parent_id", "doc_id", "metadata"],
                limit=1000
            )

            # 去重并平铺
            seen = set()
            for i, r in enumerate(results):
                text = str(r.get("chunk_text", ""))
                if not text:
                    continue
                key = text[:80]
                if key in seen:
                    continue
                seen.add(key)
                flat_chunks.append({
                    "index": len(flat_chunks),
                    "text": text,
                    "length": len(text),
                })
        except Exception as e:
            print(f"[Milvus] 查询切块失败: {e}")

        # 如果 Milvus 里没查到，尝试从原始文件重新切块
        if not flat_chunks:
            try:
                from rag.loader import DocumentLoader
                from rag.chunker import get_chunker

                file_path = doc.file_path
                if file_path and Path(file_path).exists():
                    # 加载文档
                    loader = DocumentLoader()
                    documents = loader.load(file_path)

                    # 分块
                    strategy = doc.chunk_strategy or "naive"
                    chunker = get_chunker(strategy)
                    all_chunks = []
                    for doc_data in documents:
                        chunks = chunker.chunk_text(doc_data["text"], metadata={
                            "source": doc_data.get("source", file_path),
                            "file_name": doc.title,
                            "file_path": file_path
                        })
                        all_chunks.extend(chunks)

                    # 构建 flat_chunks
                    seen = set()
                    for i, chunk in enumerate(all_chunks):
                        text = str(chunk.get("chunk_text", ""))
                        if not text:
                            continue
                        key = text[:80]
                        if key in seen:
                            continue
                        seen.add(key)
                        flat_chunks.append({
                            "index": len(flat_chunks),
                            "text": text,
                            "length": len(text),
                        })
                else:
                    print(f"[Chunks] 原始文件不存在: {file_path}")
            except Exception as e2:
                print(f"[Chunks] 重新切块失败: {e2}")

        chunks = {
            "items": flat_chunks,
            "total": len(flat_chunks),
        }

        return {
            "doc_id": doc.id,
            "title": doc.title,
            "chunk_count": doc.chunk_count or len(flat_chunks),
            "chunks": chunks
        }
    finally:
        session.close()


@router.get("/documents/strategies")
async def list_chunk_strategies(current_user: User = Depends(get_current_user)):
    """获取可用的切块策略列表"""
    return {"strategies": get_available_strategies()}


@router.get("/kb/config")
async def get_kb_config(current_user: User = Depends(get_current_user)):
    """获取知识库配置"""
    session = _get_db()
    try:
        kb = session.query(KnowledgeBase).filter(
            KnowledgeBase.created_by == current_user.id
        ).first()
        if not kb:
            return {"config": {}}
        return {"config": kb.config or {}}
    finally:
        session.close()


@router.get("/kb/list")
async def list_knowledge_bases(current_user: User = Depends(get_current_user)):
    """获取知识库列表"""
    session = _get_db()
    try:
        kbs = session.query(KnowledgeBase).filter(
            KnowledgeBase.created_by == current_user.id
        ).all()
        return {
            "knowledge_bases": [
                {
                    "id": kb.id,
                    "name": kb.name,
                    "description": kb.description,
                    "doc_count": len(kb.documents) if kb.documents else 0
                }
                for kb in kbs
            ]
        }
    finally:
        session.close()


class KBConfigUpdateRequest(BaseModel):
    embedding_model: Optional[str] = None
    suggestion_model: Optional[str] = None


@router.put("/kb/config")
async def update_kb_config(
    request: KBConfigUpdateRequest,
    current_user: User = Depends(get_current_user)
):
    """更新知识库配置"""
    session = _get_db()
    try:
        kb = session.query(KnowledgeBase).filter(
            KnowledgeBase.created_by == current_user.id
        ).first()
        if not kb:
            raise HTTPException(404, "知识库不存在")
        config = kb.config or {}
        if request.embedding_model is not None:
            from rag.llm_factory import get_embedding_dimension
            config["embedding_model"] = request.embedding_model
            config["embedding_dimension"] = get_embedding_dimension(request.embedding_model)
        if request.suggestion_model is not None:
            config["suggestion_model"] = request.suggestion_model
        kb.config = config
        session.commit()

        # embedding 模型变更后，重置检索器单例
        if request.embedding_model is not None:
            import api.routes as _routes
            _routes._retriever = None

        return {"config": config}
    finally:
        session.close()


@router.post("/documents/preview-chunks")
async def preview_chunks(
    file: UploadFile = File(...),
    chunk_strategy: str = "naive",
    chunk_size: int = 640,
    parent_chunk_size: int = 2048,
    chunk_overlap: int = 150,
    current_user: User = Depends(get_current_user)
):
    """上传文件并预览切块结果（不入库）"""
    if not file.filename:
        raise HTTPException(400, "文件名不能为空")

    ext = Path(file.filename).suffix.lower()
    if ext not in ('.md', '.txt', '.pdf', '.docx'):
        raise HTTPException(400, f"不支持的文件格式: {ext}")

    # 保存临时文件
    import uuid as _uuid
    safe_name = f"{_uuid.uuid4().hex}_{file.filename}"
    file_path = UPLOAD_DIR / safe_name
    content = await file.read()
    file_path.write_bytes(content)

    try:
        # 加载文档
        loader = DocumentLoader()
        documents = loader.load(str(file_path))

        # 切块预览
        chunker = get_chunker(
            chunk_strategy,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            parent_chunk_size=parent_chunk_size,
        )

        all_chunks = []
        for doc_data in documents:
            chunks = chunker.chunk_text(doc_data["text"], metadata={
                "source": str(file_path),
                "file_name": file.filename,
            })
            all_chunks.extend(chunks)

        # 构建预览（完整文本，提供连贯展示）
        preview = []
        full_text_parts = []
        for i, c in enumerate(all_chunks[:200]):  # 最多预览 200 块
            text = c.get("chunk_text", "")
            preview.append({
                "index": i,
                "text": text,
                "length": len(text),
                "parent_id": c.get("parent_id", 0),
            })
            full_text_parts.append(text)

        return {
            "file_name": file.filename,
            "chunk_strategy": chunk_strategy,
            "chunk_size": chunk_size,
            "parent_chunk_size": parent_chunk_size,
            "chunk_overlap": chunk_overlap,
            "total_chunks": len(all_chunks),
            "preview": preview,
            "full_text": "\n\n".join(full_text_parts),
            "temp_file": safe_name,
        }
    except Exception as e:
        # 清理临时文件
        if file_path.exists():
            os.remove(file_path)
        raise HTTPException(500, f"切块预览失败: {str(e)}")


@router.post("/documents/confirm-ingest")
async def confirm_ingest(
    request: ConfirmIngestRequest,
    current_user: User = Depends(get_current_user)
):
    """确认入库：对已上传的临时文件执行切块 + 向量化存储"""
    file_path = UPLOAD_DIR / request.temp_file
    if not file_path.exists():
        raise HTTPException(400, "临时文件不存在，请重新上传")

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

        # 更新 KB 配置中的 embedding 模型（始终使用最新选择的模型）
        if request.embedding_model:
            from rag.llm_factory import get_embedding_dimension
            kb_config = kb.config or {}
            kb_config["embedding_model"] = request.embedding_model
            kb_config["embedding_dimension"] = get_embedding_dimension(request.embedding_model)
            kb.config = kb_config

        ext = Path(request.file_name).suffix.lower()
        doc_type_map = {'.md': 'md', '.txt': 'txt', '.pdf': 'pdf', '.docx': 'docx'}

        doc = KnowledgeBaseDocument(
            kb_id=kb.id,
            title=request.file_name,
            source="upload",
            doc_type=doc_type_map.get(ext, 'txt'),
            file_path=str(file_path),
            file_size=file_path.stat().st_size,
            status=DocStatus.PROCESSING,
            chunk_strategy=request.chunk_strategy,
            embedding_model=request.embedding_model,
        )
        session.add(doc)
        session.commit()
        session.refresh(doc)
    finally:
        session.close()

    # 异步处理
    try:
        _process_document(
            doc, str(file_path),
            embedding_model=request.embedding_model,
            vl_model=request.vl_model,
            chunk_size=request.chunk_size,
            parent_chunk_size=request.parent_chunk_size,
            chunk_overlap=request.chunk_overlap,
        )

        # 用新 session 查询实际 chunk_count（doc 是 detached 对象）
        session2 = _get_db()
        try:
            d = session2.query(KnowledgeBaseDocument).get(doc.id)
            d.status = DocStatus.COMPLETED
            session2.commit()
            actual_chunk_count = d.chunk_count
        finally:
            session2.close()

        # embedding 模型变更后，重置检索器单例
        if request.embedding_model:
            import api.routes as _routes
            _routes._retriever = None

        return {
            "id": doc.id,
            "title": doc.title,
            "chunk_strategy": request.chunk_strategy,
            "chunk_count": actual_chunk_count,
            "status": "completed",
        }
    except Exception as e:
        session2 = _get_db()
        try:
            d = session2.query(KnowledgeBaseDocument).get(doc.id)
            d.status = DocStatus.FAILED
            d.error_message = str(e)
            session2.commit()
        finally:
            session2.close()
        raise HTTPException(500, f"入库失败: {str(e)}")


def _process_document(doc: KnowledgeBaseDocument, file_path: str, embedding_model: str = None, vl_model: str = None, chunk_size: int = 640, parent_chunk_size: int = 2048, chunk_overlap: int = 150):
    """处理文档：加载、分块、向量化存储"""
    from datetime import datetime
    from core.config import settings
    from database.milvus_client import get_milvus_client

    # 加载文档
    loader = DocumentLoader()
    documents = loader.load(file_path)

    # VL 多模态分析：从 PDF 提取图片并用 VL 模型生成描述
    if vl_model and file_path.lower().endswith('.pdf'):
        try:
            from rag.loader import PDFLoader
            pdf_loader = PDFLoader()
            images = pdf_loader.extract_images(file_path)
            if images:
                from rag.llm_factory import get_llm_factory
                factory = get_llm_factory()
                img_descriptions = []
                for img_info in images:
                    try:
                        desc = factory.analyze_image_sync(
                            img_info["path"],
                            "请详细描述这张图片的内容。如果是图表，请提取其中的数据和结论。如果是流程图，请描述流程步骤。如果是表格，请提取表格内容。用中文回答。",
                            vl_model
                        )
                        if desc:
                            img_descriptions.append(f"[图片 - 第{img_info['page']}页]\n{desc}")
                    except Exception as e:
                        print(f"[VL] 图片分析失败 {img_info['path']}: {e}")
                if img_descriptions:
                    documents.append({
                        "text": "\n\n".join(img_descriptions),
                        "source": file_path,
                        "type": "image_analysis"
                    })
                    print(f"[VL] 已分析 {len(img_descriptions)} 张图片")
        except Exception as e:
            print(f"[VL] 图片提取失败: {e}")

    # 分块（直接用参数，不修改全局 settings）
    strategy = doc.chunk_strategy or "naive"
    chunker = get_chunker(strategy, chunk_size=chunk_size, chunk_overlap=chunk_overlap, parent_chunk_size=parent_chunk_size)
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

    # 向量化（严格使用用户选择的模型，失败直接报错）
    texts = [c["chunk_text"] for c in all_chunks]

    if embedding_model:
        from rag.llm_factory import get_llm_factory
        factory = get_llm_factory()
        try:
            embeddings_list = factory.embed_sync(texts, embedding_model)
        except Exception as e:
            raise ValueError(f"Embedding 模型 {embedding_model} 调用失败: {e}。请检查 API Key 是否配置正确，或切换其他 Embedding 模型。")
    else:
        # 未指定模型时使用本地 BGE-M3
        from rag.retriever import get_shared_embedding_model
        model = get_shared_embedding_model()
        embeddings_list = model.encode(texts, normalize_embeddings=True)

    # 从实际 embedding 结果获取维度（而非硬编码）
    first_vec = embeddings_list[0]
    dimension = len(first_vec) if isinstance(first_vec, list) else first_vec.shape[0]

    # 存入 Milvus
    milvus = get_milvus_client()
    milvus.create_collection_if_not_exists(
        settings.milvus_collection,
        dimension=dimension,
        description="NIANAIN RAG Knowledge Base"
    )

    entities = []
    for i, chunk in enumerate(all_chunks):
        vec = embeddings_list[i] if isinstance(embeddings_list[i], list) else embeddings_list[i].tolist()
        entities.append({
            "parent_id": chunk.get("parent_id", 0),
            "doc_id": doc.id,
            "chunk_text": chunk["chunk_text"][:65535],
            "parent_text": chunk.get("parent_text", "")[:65535],
            "metadata": json.dumps(chunk.get("metadata", {}), ensure_ascii=False)[:4096],
            "child_vector": vec
        })

    milvus.insert(settings.milvus_collection, entities)

    # 用新 session 持久化 chunk_count（doc 是 detached 对象）
    chunk_count = len(all_chunks)
    session3 = _get_db()
    try:
        d = session3.query(KnowledgeBaseDocument).get(doc.id)
        d.chunk_count = chunk_count
        d.processed_at = datetime.now()
        session3.commit()
    finally:
        session3.close()
