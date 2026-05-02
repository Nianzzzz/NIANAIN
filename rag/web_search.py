"""
Tavily Web Search 模块
提供联网搜索能力，支持 query 改写、多 query 并发搜索、结果去重
"""
import json
import asyncio
import logging
from typing import List, Dict, Optional
from core.config import settings

logger = logging.getLogger(__name__)

TAVILY_API_URL = "https://api.tavily.com/search"

QUERY_REWRITE_PROMPT = """你是一个搜索查询优化器。将用户问题改写为适合搜索引擎的查询词。

规则：
1. 去除口语化表达（如"帮我查查"、"提供一下"、"请问"），保留核心关键词
2. 保留时间信息，转为标准格式（如"2026年5月"）
3. 比较类问题拆分为多条独立查询
4. 每条查询不超过15个字
5. 保留专业术语原文（如 RAG、Transformer、LoRA）
6. 中文问题用中文查询，英文术语保持原样

用户问题：{question}

直接输出 JSON 数组，不要任何其他内容：["query1", "query2"]"""


async def rewrite_search_queries(question: str, model_name: str = "qwen-turbo") -> List[str]:
    """
    用 LLM 将用户问题改写为 1-3 条精准的搜索 query。

    Args:
        question: 用户原始问题
        model_name: 用于改写的模型（默认用轻量模型降低成本）

    Returns:
        改写后的搜索 query 列表
    """
    try:
        from rag.llm_factory import LLMFactory
        factory = LLMFactory()
        prompt = QUERY_REWRITE_PROMPT.format(question=question)

        # 非流式调用，超时 10 秒
        response = await asyncio.wait_for(
            factory.generate(model_name, prompt, [], system_prompt="你是一个搜索查询优化器。只输出JSON数组，不要其他内容。"),
            timeout=10
        )

        # 从响应中提取 JSON 数组
        text = response.content.strip()
        # 处理可能被 markdown 代码块包裹的情况
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()

        queries = json.loads(text)
        if isinstance(queries, list) and all(isinstance(q, str) for q in queries):
            queries = [q.strip() for q in queries if q.strip()][:3]  # 最多 3 条
            if queries:
                logger.info(f"[QueryRewrite] '{question[:30]}' → {queries}")
                return queries

    except Exception as e:
        logger.warning(f"[QueryRewrite] 改写失败，使用原始问题: {e}")

    # 回退：直接使用原始问题
    return [question]


async def _single_search(query: str, max_results: int) -> List[Dict]:
    """单次 Tavily 搜索"""
    import aiohttp

    async with aiohttp.ClientSession() as session:
        async with session.post(
            TAVILY_API_URL,
            json={
                "api_key": settings.tavily_api_key,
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
            return [
                {
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "content": r.get("content", ""),
                    "score": r.get("score", 0),
                }
                for r in results[:max_results]
            ]


async def tavily_search(queries: List[str], max_results: Optional[int] = None) -> List[Dict]:
    """
    并发搜索多条 query，合并去重后按 score 排序。

    Args:
        queries: 搜索 query 列表
        max_results: 每条 query 的最大结果数（默认使用配置值）

    Returns:
        去重排序后的搜索结果列表
    """
    api_key = settings.tavily_api_key
    if not api_key or api_key == "your_tavily_api_key_here":
        logger.warning("[Tavily] API Key 未配置，跳过联网搜索")
        return []

    if max_results is None:
        max_results = settings.tavily_max_results

    if not queries:
        return []

    try:
        # 并发搜索所有 query
        tasks = [_single_search(q, max_results) for q in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 合并去重
        seen_urls = set()
        merged = []
        for batch in results:
            if isinstance(batch, list):
                for r in batch:
                    url = r.get("url", "")
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        merged.append(r)

        # 按 score 降序排序
        merged.sort(key=lambda x: x.get("score", 0), reverse=True)

        # 限制总结果数
        max_total = max_results * 2
        merged = merged[:max_total]

        logger.info(f"[Tavily] {len(queries)} 条 query → {len(merged)} 条去重结果")
        return merged

    except Exception as e:
        logger.warning(f"[Tavily] 搜索失败: {e}")
        return []


def format_search_results(results: List[Dict]) -> str:
    """将搜索结果格式化为上下文文本"""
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
    """将搜索结果转换为 RAG 文档格式"""
    docs = []
    for r in results:
        content = r.get("content", "")
        if len(content) > 600:
            content = content[:600] + "..."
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
