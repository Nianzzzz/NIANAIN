"""
NIANAIN 主入口
RAG 知识库系统后端服务
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
import sys

from core.config import settings
from api.routes import router
from api.kb_routes import router as kb_router
from api.note_routes import router as note_router


# 日志配置
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _validate_startup_config():
    """启动时校验关键配置"""
    errors = []
    if not settings.jwt_secret:
        errors.append("JWT_SECRET 未设置！请在 .env 文件中配置 JWT_SECRET（任意随机字符串）")
    if not settings.mysql_password:
        errors.append("MYSQL_PASSWORD 未设置！请在 .env 文件中配置 MYSQL_PASSWORD")
    if errors:
        for e in errors:
            logger.error(f"[启动校验] {e}")
        logger.error("[启动校验] 服务启动中止，请先修复上述配置问题")
        sys.exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info(f"[{settings.app_name}] 服务启动中...")

    # 关键配置校验
    _validate_startup_config()

    # 启动检查：验证本地模型路径
    import os
    model_paths = [
        settings.embedding_model_path,
        settings.reranker_model_path,
    ]
    for path in model_paths:
        if not os.path.exists(path):
            logger.warning(f"[启动检查] 模型路径不存在: {path}")

    # 初始化数据库连接
    try:
        from database.redis_client import get_redis_client
        redis_client = get_redis_client()
        logger.info("[Redis] 连接成功")
    except Exception as e:
        logger.warning(f"[Redis] 连接失败: {e}")

    try:
        from database.mysql_client import get_mysql_client
        mysql_client = get_mysql_client()
        mysql_client.create_tables()
        logger.info("[MySQL] 连接成功")
    except Exception as e:
        logger.warning(f"[MySQL] 连接失败: {e}")

    try:
        from database.milvus_client import get_milvus_client
        milvus_client = get_milvus_client()
        logger.info("[Milvus] 连接成功")
    except Exception as e:
        logger.warning(f"[Milvus] 连接失败: {e}")

    # 预加载本地 AI 模型（避免首次请求卡顿）
    try:
        from rag.retriever import get_shared_embedding_model, Reranker
        import asyncio
        await asyncio.to_thread(get_shared_embedding_model)
        logger.info("[模型] BGE-M3 Embedding 预加载完成")
    except Exception as e:
        logger.warning(f"[模型] BGE-M3 预加载失败（首次请求时重试）: {e}")

    try:
        from rag.retriever import Reranker
        import asyncio
        reranker = Reranker()
        await asyncio.to_thread(lambda: reranker.model)
        logger.info("[模型] BGE-Reranker 预加载完成")
    except Exception as e:
        logger.warning(f"[模型] BGE-Reranker 预加载失败（首次请求时重试）: {e}")

    yield

    # 关闭时
    logger.info(f"[{settings.app_name}] 服务关闭中...")
    try:
        from database.redis_client import get_redis_client
        get_redis_client().close()
    except Exception as e:
        logger.warning(f"[Redis] 关闭失败: {e}")
    try:
        from database.mysql_client import get_mysql_client
        get_mysql_client().close()
    except Exception as e:
        logger.warning(f"[MySQL] 关闭失败: {e}")
    try:
        from database.milvus_client import get_milvus_client
        get_milvus_client().close()
    except Exception as e:
        logger.warning(f"[Milvus] 关闭失败: {e}")


# 创建 FastAPI 应用
app = FastAPI(
    title="NIANAIN RAG API",
    description="AI大模型技术学习与面试准备知识库系统 - 支持多云端模型",
    version=settings.app_version,
    lifespan=lifespan
)

# 添加 CORS 中间件
_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router, prefix="/api/v1", tags=["RAG"])
app.include_router(kb_router, prefix="/api/v1", tags=["KnowledgeBase"])
app.include_router(note_router, prefix="/api/v1", tags=["Notes"])


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8001,
        reload=False,
        workers=1
    )
