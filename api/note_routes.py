"""
NIANAIN 笔记 API 路由
提供笔记 CRUD 和一键导入知识库功能
"""
import os
import tempfile
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from database.models import User, Note
from api.auth import get_current_user

router = APIRouter()


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    content: str = Field(..., min_length=1)
    session_id: int | None = None


class ImportNoteToKbRequest(BaseModel):
    kb_id: int | None = None


class NoteUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


@router.post("/notes")
async def create_note(data: NoteCreate, current_user: User = Depends(get_current_user)):
    """创建笔记"""
    from database.mysql_client import get_mysql_client
    client = get_mysql_client()
    session = client.get_session()
    try:
        note = Note(
            user_id=current_user.id,
            title=data.title,
            content=data.content,
            session_id=data.session_id
        )
        session.add(note)
        session.commit()
        session.refresh(note)
        return {
            "id": note.id,
            "title": note.title,
            "content": note.content[:200],
            "is_imported": note.is_imported,
            "created_at": note.created_at.isoformat() if note.created_at else None
        }
    finally:
        session.close()


@router.get("/notes")
async def list_notes(current_user: User = Depends(get_current_user)):
    """获取笔记列表"""
    from database.mysql_client import get_mysql_client
    client = get_mysql_client()
    session = client.get_session()
    try:
        notes = session.query(Note).filter(
            Note.user_id == current_user.id
        ).order_by(Note.updated_at.desc()).limit(50).all()
        return {
            "notes": [
                {
                    "id": n.id,
                    "title": n.title,
                    "content": n.content,
                    "is_imported": n.is_imported,
                    "kb_doc_id": n.kb_doc_id,
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                    "updated_at": n.updated_at.isoformat() if n.updated_at else None
                }
                for n in notes
            ]
        }
    finally:
        session.close()


@router.delete("/notes/{note_id}")
async def delete_note(note_id: int, current_user: User = Depends(get_current_user)):
    """删除笔记"""
    from database.mysql_client import get_mysql_client
    client = get_mysql_client()
    session = client.get_session()
    try:
        note = session.query(Note).filter(
            Note.id == note_id,
            Note.user_id == current_user.id
        ).first()
        if not note:
            raise HTTPException(404, "笔记不存在")
        session.delete(note)
        session.commit()
        return {"message": "删除成功"}
    finally:
        session.close()


@router.put("/notes/{note_id}")
async def update_note(note_id: int, data: NoteCreate, current_user: User = Depends(get_current_user)):
    """更新笔记"""
    from database.mysql_client import get_mysql_client
    client = get_mysql_client()
    session = client.get_session()
    try:
        note = session.query(Note).filter(
            Note.id == note_id,
            Note.user_id == current_user.id
        ).first()
        if not note:
            raise HTTPException(404, "笔记不存在")
        note.title = data.title
        note.content = data.content
        note.updated_at = __import__('datetime').datetime.now()
        session.commit()
        return {
            "id": note.id,
            "title": note.title,
            "content": note.content[:200],
            "updated_at": note.updated_at.isoformat() if note.updated_at else None
        }
    finally:
        session.close()


@router.post("/notes/{note_id}/to-kb")
async def import_note_to_kb(
    note_id: int,
    request: ImportNoteToKbRequest = None,
    current_user: User = Depends(get_current_user)
):
    """导入笔记到知识库"""
    from database.mysql_client import get_mysql_client
    from database.models import KnowledgeBase
    client = get_mysql_client()
    session = client.get_session()
    try:
        note = session.query(Note).filter(
            Note.id == note_id,
            Note.user_id == current_user.id
        ).first()
        if not note:
            raise HTTPException(404, "笔记不存在")

        # 如果之前导入过，先删除旧向量
        if note.is_imported and note.kb_doc_id:
            try:
                from database.milvus_client import get_milvus_client
                from core.config import settings
                milvus = get_milvus_client()
                deleted = milvus.delete_by_doc_id(settings.milvus_collection, note.kb_doc_id)
                print(f"[Notes] 清理旧向量 {deleted} 条（doc_id={note.kb_doc_id}）")
            except Exception as e:
                print(f"[Notes] 清理旧向量失败: {e}")

        # 创建临时文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            f.write(note.content)
            tmp_path = f.name

        try:
            # 获取指定的知识库，或获取/创建当前用户的默认知识库
            if request and request.kb_id:
                kb = session.query(KnowledgeBase).filter(
                    KnowledgeBase.id == request.kb_id,
                    KnowledgeBase.created_by == current_user.id
                ).first()
                if not kb:
                    raise HTTPException(404, "指定的知识库不存在")
            else:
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

            # 创建知识库文档记录
            from database.models import KnowledgeBaseDocument, DocStatus
            from api.kb_routes import _process_document

            doc = KnowledgeBaseDocument(
                kb_id=kb.id,
                title=note.title,
                doc_type="md",
                file_path=tmp_path,
                file_size=len(note.content.encode('utf-8')),
                status=DocStatus.PENDING,
                chunk_count=0
            )
            session.add(doc)
            session.commit()
            session.refresh(doc)

            # 处理文档（分块 + 嵌入 + 存入 Milvus）
            _process_document(doc, tmp_path)

            # 更新笔记状态
            note.is_imported = True
            note.kb_doc_id = doc.id
            session.commit()

            return {
                "message": "导入成功",
                "doc_id": doc.id,
                "title": note.title,
                "chunk_count": doc.chunk_count,
                "kb_name": kb.name
            }
        finally:
            # 清理临时文件
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    finally:
        session.close()
