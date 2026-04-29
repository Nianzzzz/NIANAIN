"""
NIANAIN 主入口
RAG 知识库系统后端服务
"""
import sys

# 强制清除缓存模块（开发环境）
for mod in list(sys.modules.keys()):
    if any(x in mod for x in ['auth', 'routes', 'config', 'models']):
        del sys.modules[mod]

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info(f"[{settings.app_name}] 服务启动中...")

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

    yield

    # 关闭时
    logger.info(f"[{settings.app_name}] 服务关闭中...")
    try:
        from database.redis_client import get_redis_client
        get_redis_client().close()
    except:
        pass
    try:
        from database.mysql_client import get_mysql_client
        get_mysql_client().close()
    except:
        pass
    try:
        from database.milvus_client import get_milvus_client
        get_milvus_client().close()
    except:
        pass


# 创建 FastAPI 应用
app = FastAPI(
    title="NIANAIN RAG API",
    description="AI大模型技术学习与面试准备知识库系统 - 支持多云端模型",
    version=settings.app_version,
    lifespan=lifespan
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境允许所有来源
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
