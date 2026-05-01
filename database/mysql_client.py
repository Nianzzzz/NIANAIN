"""
MySQL 数据库客户端
单例模式，使用 SQLAlchemy 连接池
"""
from typing import Optional, List, Dict, Any
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from core.config import settings
from database.models import Base, FAQ, User, LearningModule, UserModuleProgress
from database.models import ChatSession, ChatMessage, KnowledgeBase, KnowledgeBaseDocument
from database.models import SystemConfig, Note


class MySQLClient:
    """MySQL 客户端（单例）"""

    _instance: Optional["MySQLClient"] = None
    _engine = None
    _session_factory = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化连接池"""
        if not hasattr(self, "_initialized"):
            self._connect()
            self._initialized = True

    def _connect(self) -> None:
        """建立 MySQL 连接池"""
        connection_string = (
            f"mysql+pymysql://{settings.mysql_user}:{settings.mysql_password}"
            f"@{settings.mysql_host}:{settings.mysql_port}/{settings.mysql_database}"
            f"?charset=utf8mb4"
        )

        self._engine = create_engine(
            connection_string,
            poolclass=QueuePool,
            pool_size=settings.mysql_pool_size,
            max_overflow=10,
            pool_recycle=settings.mysql_pool_recycle,
            pool_pre_ping=True,
            echo=settings.debug
        )

        self._session_factory = sessionmaker(
            bind=self._engine,
            expire_on_commit=False
        )

        print(f"[MySQL] 连接到 {settings.mysql_host}:{settings.mysql_port}/{settings.mysql_database}")

    @property
    def engine(self):
        """获取引擎"""
        return self._engine

    def create_tables(self) -> None:
        """创建所有表"""
        Base.metadata.create_all(self._engine)
        print("[MySQL] 表结构创建完成")
        print(f"  - 用户表 (users)")
        print(f"  - 学习模块表 (learning_modules)")
        print(f"  - 学习进度表 (user_module_progress)")
        print(f"  - 聊天会话表 (chat_sessions)")
        print(f"  - 聊天消息表 (chat_messages)")
        print(f"  - 知识库表 (knowledge_bases)")
        print(f"  - 知识库文档表 (kb_documents)")
        print(f"  - FAQ表 (faqs)")
        print(f"  - 系统配置表 (system_configs)")
        print(f"  - 笔记表 (notes)")

    def get_session(self) -> Session:
        """获取数据库会话"""
        return self._session_factory()

    # ==================== 业务方法：FAQ 查询 ====================

    def find_faq_by_exact_match(self, question: str) -> Optional[Dict[str, Any]]:
        """
        精确匹配查询 FAQ（第二级防线）
        使用左右模糊匹配提高命中率
        """
        session = self.get_session()
        try:
            # 精确匹配 + 模糊匹配
            faq = session.query(FAQ).filter(
                (FAQ.question == question) |
                (FAQ.question.like(f"%{question}%")) |
                (FAQ.question.like(f"%{question}"))
            ).first()

            if faq:
                # 增加浏览次数
                faq.view_count += 1
                session.commit()

                return {
                    "id": faq.id,
                    "question": faq.question,
                    "answer": faq.answer,
                    "category": faq.category,
                    "view_count": faq.view_count
                }
            return None
        finally:
            session.close()

    def find_faq_by_keywords(self, question: str) -> List[Dict[str, Any]]:
        """
        关键词匹配查询 FAQ
        """
        session = self.get_session()
        try:
            # 提取关键词（简单实现：分词）
            keywords = question.replace("?", "").replace("？", "").split()
            if not keywords:
                return []

            # 构建 OR 条件
            from sqlalchemy import or_
            conditions = [FAQ.keywords.like(f"%{kw}%") for kw in keywords[:5]]

            faqs = session.query(FAQ).filter(
                or_(*conditions)
            ).order_by(FAQ.view_count.desc()).limit(5).all()

            return [
                {
                    "id": faq.id,
                    "question": faq.question,
                    "answer": faq.answer,
                    "category": faq.category,
                    "view_count": faq.view_count
                }
                for faq in faqs
            ]
        finally:
            session.close()

    def add_faq(
        self,
        question: str,
        answer: str,
        category: str = "general",
        keywords: str = ""
    ) -> int:
        """添加 FAQ"""
        session = self.get_session()
        try:
            faq = FAQ(
                question=question,
                answer=answer,
                category=category,
                keywords=keywords
            )
            session.add(faq)
            session.commit()
            return faq.id
        finally:
            session.close()

    def get_faq_stats(self) -> Dict[str, Any]:
        """获取 FAQ 统计信息"""
        session = self.get_session()
        try:
            total = session.query(FAQ).count()
            total_views = session.query(FAQ).with_entities(
                session.query(FAQ).func.sum(FAQ.view_count)
            ).scalar() or 0
            return {"total": total, "total_views": total_views}
        finally:
            session.close()

    def close(self) -> None:
        """关闭连接"""
        if self._engine:
            self._engine.dispose()


def get_mysql_client() -> MySQLClient:
    """获取 MySQL 客户端单例"""
    return MySQLClient()