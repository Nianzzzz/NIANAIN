"""
NIANAIN 数据库模型定义
包含：用户、学习模块、学习进度、聊天会话、聊天消息、知识库文档
"""
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import (
    Column, Integer, BigInteger, String, Text, DateTime, JSON, ForeignKey,
    Enum, Boolean, Float, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship


Base = declarative_base()


class UserRole(str, PyEnum):
    """用户角色"""
    STUDENT = "student"      # 学员
    INSTRUCTOR = "instructor"  # 讲师
    ADMIN = "admin"          # 管理员


class ModuleStatus(str, PyEnum):
    """模块状态"""
    DRAFT = "draft"          # 草稿
    PUBLISHED = "published"  # 已发布
    ARCHIVED = "archived"    # 已归档


class ModuleDifficulty(str, PyEnum):
    """模块难度"""
    BEGINNER = "beginner"      # 初级
    INTERMEDIATE = "intermediate"  # 中级
    ADVANCED = "advanced"      # 高级


class ProgressStatus(str, PyEnum):
    """学习进度状态"""
    NOT_STARTED = "not_started"  # 未开始
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"      # 已完成


class ChatMessageRole(str, PyEnum):
    """聊天消息角色"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class DocStatus(str, PyEnum):
    """文档处理状态"""
    PENDING = "pending"      # 待处理
    PROCESSING = "processing"  # 处理中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"        # 失败


# ==================== 核心业务表 ====================

class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False, unique=True, index=True, comment="用户名")
    email = Column(String(128), nullable=False, unique=True, index=True, comment="邮箱")
    password_hash = Column(String(256), nullable=False, comment="密码哈希")
    nickname = Column(String(64), comment="昵称")
    avatar_url = Column(String(512), comment="头像URL")
    role = Column(Enum(UserRole), default=UserRole.STUDENT, comment="角色")
    is_active = Column(Boolean, default=True, comment="是否激活")
    last_login_at = Column(DateTime, comment="最后登录时间")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 关系
    progresses = relationship("UserModuleProgress", back_populates="user", cascade="all, delete-orphan")
    chat_sessions = relationship("ChatSession", back_populates="user", cascade="all, delete-orphan")


class LearningModule(Base):
    """学习模块表（AI 学院课程）"""
    __tablename__ = "learning_modules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(256), nullable=False, comment="模块标题")
    description = Column(Text, comment="模块描述")
    category = Column(String(128), comment="分类（如：LLM基础、RAG技术）")
    difficulty = Column(Enum(ModuleDifficulty), default=ModuleDifficulty.BEGINNER, comment="难度等级")
    status = Column(Enum(ModuleStatus), default=ModuleStatus.DRAFT, comment="状态")
    order_index = Column(Integer, default=0, comment="排序索引")
    estimated_duration = Column(Integer, comment="预计学习时长（分钟）")
    cover_image = Column(String(512), comment="封面图URL")
    content_data = Column(JSON, comment="模块内容数据（JSON格式）")
    prerequisites = Column(JSON, comment="前置模块ID列表")
    created_by = Column(Integer, ForeignKey("users.id"), comment="创建者ID")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 关系
    progresses = relationship("UserModuleProgress", back_populates="module", cascade="all, delete-orphan")
    creator = relationship("User", foreign_keys=[created_by])


class UserModuleProgress(Base):
    """用户学习进度表"""
    __tablename__ = "user_module_progress"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id = Column(Integer, ForeignKey("learning_modules.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(Enum(ProgressStatus), default=ProgressStatus.NOT_STARTED, comment="进度状态")
    progress_percent = Column(Float, default=0.0, comment="完成百分比 0-100")
    current_section = Column(String(128), comment="当前学习章节")
    started_at = Column(DateTime, comment="开始时间")
    completed_at = Column(DateTime, comment="完成时间")
    last_accessed_at = Column(DateTime, default=datetime.now, comment="最后访问时间")
    study_duration = Column(Integer, default=0, comment="学习时长（分钟）")
    notes = Column(Text, comment="学习笔记")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 关系
    user = relationship("User", back_populates="progresses")
    module = relationship("LearningModule", back_populates="progresses")

    # 联合唯一索引
    __table_args__ = (
        Index("idx_user_module", "user_id", "module_id", unique=True),
    )


class ChatSession(Base):
    """聊天会话表（AI 导师）"""
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(256), comment="会话标题（自动提取）")
    context = Column(String(64), default="general", comment="会话上下文类型")
    module_id = Column(Integer, ForeignKey("learning_modules.id"), comment="关联的学习模块ID")
    knowledge_base_id = Column(Integer, ForeignKey("knowledge_bases.id"), comment="关联的知识库ID")
    is_active = Column(Boolean, default=True, comment="是否激活")
    message_count = Column(Integer, default=0, comment="消息数量")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 关系
    user = relationship("User", back_populates="chat_sessions")
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at")
    module = relationship("LearningModule")
    knowledge_base = relationship("KnowledgeBase")


class ChatMessage(Base):
    """聊天消息表"""
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(Enum(ChatMessageRole), nullable=False, comment="消息角色")
    content = Column(Text, nullable=False, comment="消息内容")
    model_used = Column(String(64), comment="使用的模型")
    tokens_used = Column(Integer, comment="消耗的token数")
    sources = Column(JSON, comment="引用来源（RAG检索结果）")
    latency_ms = Column(Integer, comment="响应延迟（毫秒）")
    is_error = Column(Boolean, default=False, comment="是否错误消息")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")

    # 关系
    session = relationship("ChatSession", back_populates="messages")


class KnowledgeBase(Base):
    """知识库表"""
    __tablename__ = "knowledge_bases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False, comment="知识库名称")
    description = Column(Text, comment="描述")
    milvus_collection = Column(String(128), comment="关联的Milvus集合名")
    config = Column(JSON, comment="配置参数（如：embedding模型、分块策略）")
    doc_count = Column(Integer, default=0, comment="文档数量")
    total_chunks = Column(Integer, default=0, comment="总块数")
    created_by = Column(Integer, ForeignKey("users.id"), comment="创建者ID")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 关系
    documents = relationship("KnowledgeBaseDocument", back_populates="knowledge_base", cascade="all, delete-orphan")
    sessions = relationship("ChatSession", back_populates="knowledge_base")


class KnowledgeBaseDocument(Base):
    """知识库文档表"""
    __tablename__ = "kb_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(512), nullable=False, comment="文档标题")
    source = Column(String(256), comment="来源")
    doc_type = Column(String(64), comment="文档类型（pdf, txt, md等）")
    file_path = Column(String(1024), comment="文件路径")
    file_size = Column(Integer, comment="文件大小（字节）")
    status = Column(Enum(DocStatus), default=DocStatus.PENDING, comment="处理状态")
    chunk_strategy = Column(String(32), default="naive", comment="切块策略: naive, markdown, qa, paper, table")
    chunk_count = Column(Integer, default=0, comment="分块数量")
    embedding_model = Column(String(128), comment="切块时使用的 embedding 模型")
    doc_metadata = Column("metadata", JSON, comment="元数据")
    processed_at = Column(DateTime, comment="处理完成时间")
    error_message = Column(Text, comment="错误信息")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 关系
    knowledge_base = relationship("KnowledgeBase", back_populates="documents")


class FAQ(Base):
    """FAQ 表（快速问答）"""
    __tablename__ = "faqs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    question = Column(String(512), nullable=False, index=True, comment="问题")
    answer = Column(Text, nullable=False, comment="答案")
    category = Column(String(128), default="general", comment="分类")
    keywords = Column(String(512), comment="关键词（逗号分隔）")
    view_count = Column(Integer, default=0, comment="浏览次数")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class SystemConfig(Base):
    """系统配置表"""
    __tablename__ = "system_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    config_key = Column(String(128), nullable=False, unique=True, index=True, comment="配置键")
    config_value = Column(Text, comment="配置值")
    description = Column(String(512), comment="描述")
    updated_by = Column(Integer, ForeignKey("users.id"), comment="更新者ID")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class ProviderConfig(Base):
    """模型厂商配置表"""
    __tablename__ = "provider_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_id = Column(String(64), nullable=False, comment="厂商ID: dashscope, deepseek, openai, custom...")
    api_key = Column(String(512), comment="API Key（加密存储）")
    base_url = Column(String(512), comment="自定义 base_url")
    models = Column(JSON, comment="该厂商下可用的模型列表")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    user = relationship("User", backref="provider_configs")

    __table_args__ = (
        Index("idx_user_provider", "user_id", "provider_id", unique=True),
    )


class Note(Base):
    """笔记表"""
    __tablename__ = "notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True, comment="用户ID")
    title = Column(String(512), nullable=False, comment="笔记标题")
    content = Column(Text, nullable=False, comment="笔记内容")
    session_id = Column(BigInteger, nullable=True, comment="来源会话ID")
    is_imported = Column(Boolean, default=False, comment="是否已导入知识库")
    kb_doc_id = Column(Integer, nullable=True, comment="导入到知识库后的文档ID")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    user = relationship("User", backref="notes")
