"""
NIANAIN 核心配置模块
统一管理 Milvus、Redis、MySQL、环境变量等配置
"""
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field

# 加载 .env 文件
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_env_path)


class Settings(BaseSettings):
    """全局配置类 - 从环境变量读取配置"""

    # ==================== Milvus 配置 ====================
    milvus_host: str = Field(default="localhost", description="Milvus 服务地址")
    milvus_port: int = Field(default=19530, description="Milvus 端口")
    milvus_user: str = Field(default="", description="Milvus 用户名")
    milvus_password: str = Field(default="", description="Milvus 密码")
    milvus_collection: str = Field(default="nianain_docs", description="默认 Collection 名称")

    # ==================== Redis 配置 ====================
    redis_host: str = Field(default="localhost", description="Redis 地址")
    redis_port: int = Field(default=6379, description="Redis 端口")
    redis_password: str = Field(default="", description="Redis 密码")
    redis_db: int = Field(default=0, description="Redis 数据库编号")
    redis_cache_ttl: int = Field(default=3600, description="缓存 TTL（秒）")

    # ==================== MySQL 配置 ====================
    mysql_host: str = Field(default="localhost", description="MySQL 地址")
    mysql_port: int = Field(default=3306, description="MySQL 端口")
    mysql_user: str = Field(default="root", description="MySQL 用户名")
    mysql_password: str = Field(default="12345678", description="MySQL 密码")
    mysql_database: str = Field(default="nianain", description="数据库名称")
    mysql_pool_size: int = Field(default=10, description="连接池大小")
    mysql_pool_recycle: int = Field(default=3600, description="连接回收时间")

    # ==================== 本地模型路径（绝对路径） ====================
    embedding_model_path: str = Field(
        default=r"D:\黑马程序员\课堂资料\AI大模型课程(杰哥)\Itcast_qa_system\rag_qa\models\bge-m3",
        description="Embedding 模型本地路径"
    )
    reranker_model_path: str = Field(
        default=r"D:\黑马程序员\课堂资料\AI大模型课程(杰哥)\Itcast_qa_system\rag_qa\models\bge-reranker-large",
        description="Reranker 模型本地路径"
    )
    segmentation_model_path: str = Field(
        default=r"D:\黑马程序员\课堂资料\AI大模型课程(杰哥)\Itcast_qa_system\rag_qa\models\nlp_bert_document-segmentation_chinese-base",
        description="语义分割模型本地路径"
    )
    bert_base_chinese_path: str = Field(
        default=r"D:\AI-Models\Bert\bert-base-chinese",
        description="BERT-Base-Chinese 模型路径"
    )
    intent_model_path: str = Field(
        default=r"D:\AI-Models\Bert\bert-base-chinese",
        description="意图识别模型路径"
    )

    # ==================== RAG 模型配置 ====================
    embedding_model: str = Field(default="BAAI/bge-m3", description="Embedding 模型名称")
    reranker_model: str = Field(default="BAAI/bge-reranker-v2-m3", description="Reranker 模型名称")
    embedding_device: str = Field(default="cpu", description="Embedding 设备")

    # ==================== Ollama 本地 LLM 配置（已废弃，保留兼容） ====================
    ollama_base_url: str = Field(default="http://localhost:11434", description="Ollama 服务地址")
    ollama_model: str = Field(default="qwen3.5:0.8b", description="Ollama 模型名称")
    ollama_temperature: float = Field(default=0.7, description="Ollama 温度参数")
    ollama_timeout: int = Field(default=15, description="Ollama 请求超时（秒）")
    ollama_enabled: bool = Field(default=False, description="是否启用 Ollama")

    # ==================== 云端大模型配置 ====================
    # 阿里云百炼 (Qwen 系列)
    dashscope_api_key: str = Field(default="", description="阿里云百炼 API Key")
    dashscope_base_url: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1", description="百炼 API 地址")

    # DeepSeek
    deepseek_api_key: str = Field(default="", description="DeepSeek API Key")
    deepseek_base_url: str = Field(default="https://api.deepseek.com/v1", description="DeepSeek API 地址")

    # NVIDIA NIM
    nvidia_api_key: str = Field(default="", description="NVIDIA API Key")

    # ==================== Tavily Web Search 配置 ====================
    tavily_api_key: str = Field(default="", description="Tavily API Key")
    tavily_max_results: int = Field(default=5, description="Tavily 最大搜索结果数")

    # JWT 鉴权
    jwt_secret: str = Field(default="your_jwt_secret_key_change_this_in_production", description="JWT 密钥")
    jwt_algorithm: str = Field(default="HS256", description="JWT 算法")
    jwt_expire_hours: int = Field(default=24, description="JWT 过期时间（小时）")

    # ==================== LLM 配置 ====================
    anthropic_api_key: str = Field(default="", description="Anthropic API Key")
    anthropic_model: str = Field(default="claude-3-5-sonnet-20241022", description="LLM 模型")
    anthropic_max_tokens: int = Field(default=4096, description="最大输出 token 数")

    # ==================== 应用配置 ====================
    app_name: str = Field(default="NIANAIN", description="应用名称")
    app_version: str = Field(default="2.0.0", description="应用版本")
    debug: bool = Field(default=False, description="调试模式")

    # ==================== RAG 策略配置 ====================
    top_k: int = Field(default=5, description="召回文档数量")
    rerank_top_k: int = Field(default=3, description="重排序后保留数量")
    chunk_size: int = Field(default=640, description="子块大小（字符）")
    parent_chunk_size: int = Field(default=2048, description="父块大小（字符）")
    chunk_overlap: int = Field(default=150, description="块重叠大小（字符）")

    # ==================== 混合检索配置 ====================
    sparse_weight: float = Field(default=0.3, description="稀疏向量权重")
    dense_weight: float = Field(default=0.7, description="稠密向量权重")
    sparse_threshold: float = Field(default=0.92, description="稀疏检索分数阈值")
    hybrid_fusion: str = Field(default="weighted_sum", description="混合融合方法")

    # ==================== 缓存与 FAQ 配置 ====================
    faq_auto_add_threshold: int = Field(default=3, description="FAQ 自动添加触发次数")
    faq_auto_add_window: int = Field(default=86400, description="FAQ 统计窗口（秒）")

    # ==================== 模型默认参数 ====================
    default_model: str = Field(default="qwen-max", description="默认模型")
    default_temperature: float = Field(default=0.7, description="默认温度")
    default_max_tokens: int = Field(default=8192, description="默认最大 token 数")


class Config:
    env_file = ".env"
    env_file_encoding = "utf-8"
    case_sensitive = False


# 全局配置实例
settings = Settings()


def get_settings() -> Settings:
    """获取配置实例"""
    return settings