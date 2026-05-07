"""
Tavily Web Search 模块
参考 RAGFlow 实现：直接搜索、结果当 chunks 用、不做 query 改写
"""
import logging
from typing import List, Dict, Optional
from core.config import settings

logger = logging.getLogger(__name__)

TAVILY_API_URL = "https://api.tavily.com/search"


def _get_tavily_api_key() -> str:
    """获取 Tavily API Key：优先数据库，兜底环境变量"""
    try:
        from database.mysql_client import get_mysql_client
        from database.models import SystemConfig
        mysql = get_mysql_client()
        session = mysql.get_session()
        try:
            config = session.query(SystemConfig).filter(
                SystemConfig.config_key == "tavily_api_key"
            ).first()
            if config and config.config_value:
                return config.config_value
        finally:
            session.close()
    except Exception:
        pass
    return settings.tavily_api_key


def tavily_search(question: str, max_results: int = 6) -> List[Dict]:
    """
    Tavily 搜索（同步，参考 RAGFlow tavily_conn.py）
    直接用用户原问题搜索，search_depth="advanced" 获取最新结果。
    """
    api_key = _get_tavily_api_key()
    if not api_key or api_key == "your_tavily_api_key_here":
        logger.warning("[Tavily] API Key 未配置，跳过联网搜索")
        return []

    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=api_key)
        logger.info(f"[Tavily] Q: {question}")
        response = client.search(
            query=question,
            search_depth="advanced",
            max_results=max_results,
        )
        results = [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "score": r.get("score", 0),
            }
            for r in response.get("results", [])
        ]
        logger.info(f"[Tavily] {len(results)} 条结果")
        for r in results[:3]:
            logger.info(f"[Tavily] R: {r['content'][:128]}...")
        return results
    except ImportError:
        logger.warning("[Tavily] tavily-python 未安装，尝试 aiohttp 方式")
        return _tavily_search_http(question, max_results, api_key)
    except Exception as e:
        logger.warning(f"[Tavily] 搜索失败: {e}")
        return []


def _tavily_search_http(question: str, max_results: int, api_key: str) -> List[Dict]:
    """aiohttp 兜底方式（当 tavily-python 未安装时）"""
    import aiohttp
    import asyncio

    async def _search():
        async with aiohttp.ClientSession() as session:
            async with session.post(
                TAVILY_API_URL,
                json={
                    "api_key": api_key,
                    "query": question,
                    "max_results": max_results,
                    "search_depth": "advanced",
                    "include_answer": False,
                },
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    logger.warning(f"[Tavily] API 返回错误: {resp.status}, body: {body[:200]}")
                    return []
                data = await resp.json()
                return [
                    {
                        "title": r.get("title", ""),
                        "url": r.get("url", ""),
                        "content": r.get("content", ""),
                        "score": r.get("score", 0),
                    }
                    for r in data.get("results", [])[:max_results]
                ]

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, _search()).result()
        return loop.run_until_complete(_search())
    except Exception as e:
        logger.warning(f"[Tavily] aiohttp 搜索失败: {e}")
        return []


async def test_tavily_connection() -> bool:
    """测试 Tavily API 连通性"""
    api_key = _get_tavily_api_key()
    if not api_key or api_key == "your_tavily_api_key_here":
        return False

    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=api_key)
        response = client.search(query="hello", max_results=1, search_depth="basic")
        return "results" in response
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"[Tavily] 连通性测试失败: {e}")
        return False

    # aiohttp 兜底
    import aiohttp
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                TAVILY_API_URL,
                json={"api_key": api_key, "query": "hello", "max_results": 1, "search_depth": "basic"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return "results" in data
                return False
    except Exception as e:
        logger.warning(f"[Tavily] 连通性测试失败: {e}")
        return False


def format_search_results_as_docs(results: List[Dict]) -> List[Dict]:
    """
    将搜索结果转换为 RAG 文档格式（参考 RAGFlow retrieve_chunks）。
    和知识库 chunks 格式一致，直接合并到检索结果中。
    """
    docs = []
    for r in results:
        content = r.get("content", "")
        docs.append({
            "chunk_text": f"[{r.get('title', '')}] {content}",
            "parent_text": content,
            "metadata": {
                "source": r.get("url", ""),
                "file_name": r.get("title", ""),
                "file_path": r.get("url", ""),
            },
            "score": r.get("score", 0),
        })
    return docs
