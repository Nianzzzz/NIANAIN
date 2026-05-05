"""
Redis 缓存客户端
单例模式，支持精确匹配高频提问的缓存
"""
import json
from typing import Optional, Any
import redis
from core.config import settings


class RedisClient:
    """Redis 客户端（单例）"""

    _instance: Optional["RedisClient"] = None
    _client: Optional[redis.Redis] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化连接"""
        if not hasattr(self, "_initialized"):
            self._connect()
            self._initialized = True

    def _connect(self) -> None:
        """建立 Redis 连接"""
        self._client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            password=settings.redis_password if settings.redis_password else None,
            db=settings.redis_db,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        # 测试连接
        self._client.ping()
        print(f"[Redis] 连接到 {settings.redis_host}:{settings.redis_port}/{settings.redis_db}")

    @property
    def client(self) -> redis.Redis:
        """获取 Redis 客户端"""
        return self._client

    def get(self, key: str) -> Optional[str]:
        """获取缓存值"""
        try:
            return self._client.get(key)
        except Exception as e:
            print(f"[Redis] GET 错误: {e}")
            return None

    def set(
        self,
        key: str,
        value: str,
        ttl: int = None
    ) -> bool:
        """设置缓存值"""
        try:
            expire = ttl or settings.redis_cache_ttl
            return self._client.setex(key, expire, value)
        except Exception as e:
            print(f"[Redis] SET 错误: {e}")
            return False

    def delete(self, key: str) -> bool:
        """删除缓存"""
        try:
            return bool(self._client.delete(key))
        except Exception as e:
            print(f"[Redis] DELETE 错误: {e}")
            return False

    def exists(self, key: str) -> bool:
        """检查 key 是否存在"""
        try:
            return bool(self._client.exists(key))
        except Exception as e:
            print(f"[Redis] EXISTS 错误: {e}")
            return False

    # ==================== 业务方法：RAG 缓存 ====================

    @staticmethod
    def _cache_key(query: str) -> str:
        """稳定的缓存键（使用 hashlib 替代不稳定的 hash()）"""
        import hashlib
        return f"rag:answer:{hashlib.md5(query.encode()).hexdigest()}"

    def get_cached_answer(self, query: str) -> Optional[str]:
        """获取缓存的问答结果"""
        cache_key = self._cache_key(query)
        cached = self.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except json.JSONDecodeError:
                return cached
        return None

    def cache_answer(
        self,
        query: str,
        answer: str,
        ttl: int = None
    ) -> bool:
        """
        缓存问答结果
        支持设置不同的 TTL
        """
        cache_key = self._cache_key(query)
        try:
            value = json.dumps(answer, ensure_ascii=False)
            return self.set(cache_key, value, ttl)
        except Exception as e:
            print(f"[Redis] 缓存答案错误: {e}")
            return False

    def track_query_frequency(self, query: str) -> int:
        """追踪查询频率，返回当前计数"""
        import hashlib
        key = f"rag:freq:{hashlib.md5(query.encode()).hexdigest()}"
        try:
            count = self._client.incr(key)
            self._client.expire(key, settings.faq_auto_add_window)
            return count
        except Exception:
            return 0

    def get_query_frequency(self, query: str) -> int:
        """获取查询的当前频率计数"""
        import hashlib
        key = f"rag:freq:{hashlib.md5(query.encode()).hexdigest()}"
        try:
            val = self._client.get(key)
            return int(val) if val else 0
        except Exception:
            return 0

    def reset_query_frequency(self, query: str) -> None:
        """重置查询频率计数"""
        import hashlib
        key = f"rag:freq:{hashlib.md5(query.encode()).hexdigest()}"
        try:
            self._client.delete(key)
        except Exception:
            pass

    def invalidate_pattern(self, pattern: str) -> int:
        """批量删除匹配 pattern 的 key（使用 SCAN 避免阻塞）"""
        try:
            deleted = 0
            cursor = 0
            while True:
                cursor, keys = self._client.scan(cursor=cursor, match=pattern, count=100)
                if keys:
                    deleted += self._client.delete(*keys)
                if cursor == 0:
                    break
            return deleted
        except Exception as e:
            print(f"[Redis] 批量删除错误: {e}")
            return 0

    def close(self) -> None:
        """关闭连接"""
        if self._client:
            self._client.close()


def get_redis_client() -> RedisClient:
    """获取 Redis 客户端单例"""
    return RedisClient()