"""
Tavily Web Search 模块
提供联网搜索能力，支持检索为空时的强制兜底
"""
import logging
from typing import List, Dict, Optional
from core.config import settings

logger = logging.getLogger(__name__)

TAVILY_API_URL = "https://api.tavily.com/search"


async def tavily_search(query: str, max_results: Optional[int] = None) -> List[Dict]:
    """
    调用 Tavily API 进行联网搜索

    Args:
        query: 搜索查询
        max_results: 最大结果数（默认使用配置值）

    Returns:
        搜索结果列表 [{"title", "url", "content", "score"}, ...]
    """
    api_key = settings.tavily_api_key
    if not api_key or api_key == "your_tavily_api_key_here":
        logger.warning("[Tavily] API Key 未配置，跳过联网搜索")
        return []

    if max_results is None:
        max_results = settings.tavily_max_results

    try:
        import aiohttp

        async with aiohttp.ClientSession() as session:
            async with session.post(
                TAVILY_API_URL,
                json={
                    "api_key": api_key,
                    "query": query,
                    "max_results": max_results,
                    "search_depth": "basic",
                    "include_answer": False,
                },
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    logger.warning(f"[Tavily] API 返回错误: {resp.status}")
                    return []

                data = await resp.json()
                results = data.get("results", [])

                formatted = []
                for r in results[:max_results]:
                    formatted.append({
                        "title": r.get("title", ""),
                        "url": r.get("url", ""),
                        "content": r.get("content", ""),
                        "score": r.get("score", 0),
                    })

                logger.info(f"[Tavily] 搜索 '{query[:50]}' 返回 {len(formatted)} 条结果")
                return formatted

    except Exception as e:
        logger.warning(f"[Tavily] 搜索失败: {e}")
        return []


def format_search_results(results: List[Dict]) -> str:
    """
    将搜索结果格式化为上下文文本

    Args:
        results: 搜索结果列表

    Returns:
        格式化后的文本
    """
    if not results:
        return "（未找到相关网络搜索结果）"

    parts = []
    for i, r in enumerate(results, 1):
        parts.append(
            f"【网络结果 {i}】{r.get('title', '')}\n"
            f"URL: {r.get('url', '')}\n"
            f"{r.get('content', '')}"
        )

    return "\n\n".join(parts)


def format_search_results_as_docs(results: List[Dict]) -> List[Dict]:
    """
    将搜索结果转换为类似 RAG 文档的格式，方便 integrate 到 context_docs

    Args:
        results: 搜索结果列表

    Returns:
        文档列表
    """
    docs = []
    for r in results:
        docs.append({
            "chunk_text": f"[{r.get('title', '')}] {r.get('content', '')}",
            "parent_text": r.get("content", ""),
            "metadata": {
                "source": r.get("url", ""),
                "file_name": r.get("title", ""),
                "file_path": r.get("url", ""),
            },
            "score": r.get("score", 0),
        })
    return docs
