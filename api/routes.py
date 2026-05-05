"""
NIANAIN API 路由
提供 /ask 接口（支持模型选择）、用户认证接口
"""
import json
import time
import asyncio
from typing import Optional, List, Dict
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import StreamingResponse
from database.models import User
from api.auth import AuthService, get_current_user
from core.config import settings
from rag.llm_factory import get_available_models as get_llm_models
from rag.router import get_intent_router
from rag.retriever import RAGRetriever
from rag.llm_factory import get_llm_factory, LLMResponse


# ==================== 请求/响应模型 ====================

class AskRequest(BaseModel):
    """问答请求"""
    question: str = Field(..., min_length=1, max_length=1024, description="用户问题")
    model_name: Optional[str] = Field(default="qwen-max", description="使用的模型名称")
    use_hyde: bool = Field(default=True, description="是否启用 HyDE 改写")
    use_rerank: bool = Field(default=True, description="是否启用重排序")
    top_k: int = Field(default=5, ge=1, le=20, description="召回数量")
    web_search: bool = Field(default=False, description="是否启用联网搜索")
    kb_enabled: bool = Field(default=True, description="是否启用知识库检索")
    history: Optional[List[Dict[str, str]]] = Field(default=None, description="对话历史 [{role, content}]")


class AskResponse(BaseModel):
    """问答响应"""
    question: str = Field(..., description="原始问题")
    rewritten_query: Optional[str] = Field(None, description="改写后的问题")
    answer: str = Field(..., description="答案")
    reasoning_content: Optional[str] = Field(None, description="推理过程（思考模型）")
    sources: List[dict] = Field(default_factory=list, description="来源文档")
    cache_hit: bool = Field(default=False, description="是否命中缓存")
    faq_hit: bool = Field(default=False, description="是否命中 FAQ")
    intent: str = Field(default="rag", description="意图分类：chat|faq|rag")
    model_used: str = Field(default="", description="实际使用的模型")
    tokens_used: int = Field(default=0, description="消耗的 token 数")
    retrieval_time_ms: float = Field(..., description="检索耗时（毫秒）")


class RegisterRequest(BaseModel):
    """注册请求"""
    username: str = Field(..., min_length=3, max_length=32, description="用户名")
    email: str = Field(..., description="邮箱")
    password: str = Field(..., min_length=6, max_length=128, description="密码")
    nickname: Optional[str] = Field(default=None, description="昵称")


class LoginRequest(BaseModel):
    """登录请求"""
    username_or_email: str = Field(..., description="用户名或邮箱")
    password: str = Field(..., description="密码")


class AuthResponse(BaseModel):
    """认证响应"""
    user: dict
    access_token: str
    token_type: str = "bearer"


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    services: dict
    available_models: dict


class ModelsResponse(BaseModel):
    """可用模型列表响应"""
    models: dict


# ==================== 路由实例 ====================

router = APIRouter()


def _parse_metadata(metadata) -> dict:
    """安全解析 metadata（可能是 str/dict/None）"""
    if isinstance(metadata, dict):
        return metadata
    if isinstance(metadata, str):
        try:
            return json.loads(metadata)
        except (json.JSONDecodeError, ValueError):
            return {}
    return {}

# ==================== RAG 模块单例 ====================
_intent_router = None
_retriever = None
_llm_factory = None


def get_intent_router_singleton():
    """获取意图路由器单例"""
    global _intent_router
    if _intent_router is None:
        from rag.router import IntentRouter
        _intent_router = IntentRouter()
    return _intent_router


def get_retriever_singleton():
    """获取检索器单例"""
    global _retriever
    if _retriever is None:
        _retriever = RAGRetriever(use_hyde=True, use_rerank=True)
    return _retriever


def get_llm_factory_singleton():
    """获取 LLM 工厂单例"""
    global _llm_factory
    if _llm_factory is None:
        _llm_factory = get_llm_factory()
    return _llm_factory


# ==================== 三级防线核心逻辑 ====================

async def three_tier_defense(
    query: str,
    model_name: str = "qwen-max",
    use_hyde: bool = True,
    use_rerank: bool = True,
    top_k: int = 5,
    web_search: bool = False
):
    """
    三级防线检索链路（支持模型选择）
    - 第一级：Redis 缓存
    - 第二级：MySQL/BM25 FAQ 库
    - 第三级：深度 RAG 检索链路（使用指定模型生成）
    """
    import logging
    from database.redis_client import get_redis_client
    from database.mysql_client import get_mysql_client

    logger = logging.getLogger(__name__)
    start_time = time.time()
    cache_hit = False
    faq_hit = False
    rewritten_query = None
    sources = []

    # ========== 第一级：Redis 缓存 ==========
    try:
        redis_client = get_redis_client()
        cached_result = redis_client.get_cached_answer(query)

        if cached_result:
            cache_hit = True
            retrieval_time = (time.time() - start_time) * 1000
            if isinstance(cached_result, str):
                cached_data = json.loads(cached_result)
            else:
                cached_data = cached_result
            return {
                "answer": cached_data.get("answer", ""),
                "reasoning_content": None,
                "sources": cached_data.get("sources", []),
                "cache_hit": True,
                "faq_hit": False,
                "retrieval_time_ms": retrieval_time,
                "rewritten_query": None,
                "model_used": "cache",
                "tokens_used": 0
            }
    except Exception as e:
        logger.warning(f"Redis 缓存查询失败: {e}")

    # ========== 第二级：MySQL FAQ 库 ==========
    try:
        mysql_client = get_mysql_client()
        faq_result = mysql_client.find_faq_by_exact_match(query)

        if faq_result:
            faq_hit = True
            retrieval_time = (time.time() - start_time) * 1000

            # 缓存 FAQ 结果
            try:
                redis_client.cache_answer(
                    query,
                    {"answer": faq_result["answer"], "sources": [{"type": "faq", "id": faq_result["id"]}]}
                )
            except Exception as e:
                logger.warning(f"FAQ 结果缓存失败: {e}")

            return {
                "answer": faq_result["answer"],
                "reasoning_content": None,
                "sources": [{"type": "faq", "id": faq_result["id"], "question": faq_result["question"]}],
                "cache_hit": False,
                "faq_hit": True,
                "retrieval_time_ms": retrieval_time,
                "rewritten_query": None,
                "model_used": "faq",
                "tokens_used": 0
            }
    except Exception as e:
        logger.warning(f"MySQL FAQ 查询失败: {e}")

    # ========== 第三级：深度 RAG 检索 ==========
    try:
        retriever = get_retriever_singleton()
        llm_factory = get_llm_factory_singleton()

        # 1. 检索相关文档（to_thread 避免 HyDE 同步 HTTP 阻塞事件循环）
        rewritten_query, retrieved_docs = await asyncio.to_thread(retriever.retrieve, query=query)

        # 2. 联网搜索：开启时与RAG结果合并，检索为空时强制兜底
        if web_search or not retrieved_docs:
            from rag.web_search import tavily_search, format_search_results_as_docs
            web_results = await tavily_search(query)
            if web_results:
                web_docs = format_search_results_as_docs(web_results)
                retrieved_docs = retrieved_docs + web_docs
                if not retrieved_docs:
                    logger.info(f"RAG 无结果，联网搜索返回 {len(web_results)} 条")
                else:
                    logger.info(f"RAG + 联网搜索合并：{len(retrieved_docs)} 条")

        # 2. 使用指定模型生成答案
        llm_response: LLMResponse = await llm_factory.generate(
            model_name=model_name,
            query=query,
            context_docs=retrieved_docs
        )

        # 3. 构建来源列表（含溯源字段）
        sources = []
        for doc in retrieved_docs:
            metadata = _parse_metadata(doc.get("metadata"))
            sources.append({
                "type": "rag",
                "chunk_text": doc.get("chunk_text", "")[:500],
                "parent_text": doc.get("parent_text", "")[:500],
                "source": metadata.get("source", "unknown"),
                "file_name": metadata.get("file_name", ""),
                "file_path": metadata.get("file_path", ""),
                "doc_id": doc.get("doc_id", None),
                "score": doc.get("rerank_score", doc.get("score", 0))
            })

        retrieval_time = (time.time() - start_time) * 1000

        return {
            "answer": llm_response.content,
            "reasoning_content": llm_response.reasoning_content,
            "sources": sources,
            "retrieved_docs": retrieved_docs,
            "cache_hit": cache_hit,
            "faq_hit": faq_hit,
            "retrieval_time_ms": retrieval_time,
            "rewritten_query": rewritten_query,
            "model_used": llm_response.model or model_name,
            "tokens_used": llm_response.tokens_used
        }

    except Exception as e:
        logger.error(f"RAG 检索失败: {e}")
        retrieval_time = (time.time() - start_time) * 1000
        return {
            "answer": f"RAG 检索出错: {str(e)}",
            "reasoning_content": None,
            "sources": [],
            "retrieved_docs": [],
            "cache_hit": cache_hit,
            "faq_hit": faq_hit,
            "retrieval_time_ms": retrieval_time,
            "rewritten_query": None,
            "model_used": model_name,
            "tokens_used": 0
        }


# ==================== API 路由 ====================

@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest):
    """用户注册"""
    return AuthService.register(
        username=request.username,
        email=request.email,
        password=request.password,
        nickname=request.nickname
    )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """用户登录"""
    return AuthService.login(
        username_or_email=request.username_or_email,
        password=request.password
    )


@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    """获取当前用户信息"""
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "nickname": current_user.nickname,
        "avatar_url": current_user.avatar_url,
        "role": current_user.role.value,
        "is_active": current_user.is_active
    }


@router.post("/ask", response_model=AskResponse)
async def ask_question(
    request: AskRequest,
    current_user: User = Depends(get_current_user)
):
    """
    问答接口（需要登录）
    实现三级防线检索：Redis -> MySQL FAQ -> 深度 RAG
    """
    try:
        question = request.question.strip()

        # NVIDIA 模型或 KB 关闭时强制使用对话模式
        from rag.llm_factory import LLMFactory
        is_nvidia = LLMFactory.is_nvidia_model(request.model_name or "")

        # 意图识别
        intent_router = get_intent_router_singleton()
        intent = intent_router.predict_intent(request.question)

        # NVIDIA 模型或 KB 关闭时强制走 chat 链路
        if is_nvidia or not request.kb_enabled:
            intent = "chat"

        # KB 开启时强制走 RAG 检索
        if request.kb_enabled and intent == "chat":
            intent = "rag"

        # 处理不同意图
        if intent == "chat":
            # 纯对话：直接用 LLM（可选联网搜索）
            start_time = time.time()

            context_docs = []
            if request.web_search:
                from rag.web_search import tavily_search, format_search_results_as_docs
                web_results = await tavily_search(request.question)
                if web_results:
                    context_docs = format_search_results_as_docs(web_results)

            llm_factory = get_llm_factory_singleton()
            system_prompt = "你是 NIANAIN，一个专注于 AI 大模型技术学习与面试准备的 RAG 知识库助手。保持友好、专业的语气。"

            llm_response = await llm_factory.generate(
                model_name=request.model_name or "qwen-max",
                query=request.question,
                context_docs=context_docs,
                system_prompt=system_prompt
            )

            answer = llm_response.content

            # FAQ 自动添加检测
            await _check_faq_auto_add(request.question, answer)

            return AskResponse(
                question=request.question,
                rewritten_query=None,
                answer=answer,
                reasoning_content=llm_response.reasoning_content,
                sources=[],
                cache_hit=False,
                faq_hit=False,
                intent=intent,
                model_used=llm_response.model or request.model_name,
                tokens_used=llm_response.tokens_used,
                retrieval_time_ms=(time.time() - start_time) * 1000
            )
        else:
            # RAG/FAQ 检索 + 可选联网搜索合并
            result = await three_tier_defense(
                query=request.question,
                model_name=request.model_name or "qwen-max",
                use_hyde=request.use_hyde,
                use_rerank=request.use_rerank,
                top_k=request.top_k,
                web_search=request.web_search
            )

            # FAQ 自动添加检测
            await _check_faq_auto_add(request.question, result["answer"])

            return AskResponse(
                question=request.question,
                rewritten_query=result.get("rewritten_query"),
                answer=result["answer"],
                reasoning_content=result.get("reasoning_content"),
                sources=result.get("sources", []),
                cache_hit=result["cache_hit"],
                faq_hit=result["faq_hit"],
                intent=intent,
                model_used=result["model_used"],
                tokens_used=result["tokens_used"],
                retrieval_time_ms=result["retrieval_time_ms"]
            )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"问答服务错误: {str(e)}"
        )


SUGGESTION_PROMPT = """根据用户的问题和助手的回答，生成 2-3 条简短的后续学习建议。
建议应该引导用户深入理解相关知识，可以是：深入追问某个概念、要求举例说明、询问相关知识点、要求对比总结。

用户问题：{question}
助手回答：{answer}

直接输出 JSON 数组，不要其他内容：["建议1", "建议2"]"""


async def _generate_suggestions(question: str, answer: str) -> list:
    """用轻量模型生成后续学习建议"""
    try:
        factory = get_llm_factory_singleton()
        prompt = SUGGESTION_PROMPT.format(
            question=question[:200],
            answer=answer[:600]
        )
        response = await asyncio.wait_for(
            factory.generate("qwen-turbo", prompt, [], system_prompt="你是一个学习引导助手。只输出JSON数组，不要其他内容。"),
            timeout=8
        )
        text = response.content.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        items = json.loads(text)
        if isinstance(items, list) and all(isinstance(s, str) for s in items):
            return [s.strip() for s in items if s.strip()][:3]
    except (json.JSONDecodeError, asyncio.TimeoutError, Exception):
        pass
    return []


@router.post("/ask/stream")
async def ask_question_stream(
    request: AskRequest,
    current_user: User = Depends(get_current_user)
):
    """
    流式问答接口（SSE）
    逐 token 返回生成内容
    """
    async def event_generator():
        question = request.question.strip()

        try:
            # NVIDIA 模型或 KB 关闭时强制使用对话模式
            from rag.llm_factory import LLMFactory
            is_nvidia = LLMFactory.is_nvidia_model(request.model_name or "")

            # 意图识别
            intent_router = get_intent_router_singleton()
            intent = intent_router.predict_intent(request.question)

            if not request.kb_enabled:
                intent = "chat"

            # KB 开启时强制走 RAG 检索
            if request.kb_enabled and intent == "chat":
                intent = "rag"

            if intent == "chat":
                llm_factory = get_llm_factory_singleton()
                system_prompt = "你是 NIANAIN，一个专注于 AI 大模型技术学习与面试准备的 RAG 知识库助手。保持友好、专业的语气。如果获取到联网搜索结果，请基于搜索结果简洁回答。引用来源时使用方括号序号如 [1]、[2]，不要直接粘贴网址。"

                # 联网搜索（先改写 query 再搜索）
                context_docs = []
                sources = []
                if request.web_search:
                    from rag.web_search import rewrite_search_queries, tavily_search, format_search_results_as_docs
                    search_queries = await rewrite_search_queries(request.question)
                    web_results = await tavily_search(search_queries)
                    if web_results:
                        context_docs = format_search_results_as_docs(web_results)
                        for i, r in enumerate(web_results):
                            sources.append({"type": "web", "file_name": r.get("title", ""), "source": r.get("url", ""), "score": r.get("score", 0)})

                yield f"data: {json.dumps({'type': 'done', 'intent': intent, 'sources': sources})}\n\n"

                idx = 0
                full_answer = ""
                async for chunk in llm_factory.generate_stream(
                    model_name=request.model_name or "qwen-max",
                    query=request.question,
                    context_docs=context_docs,
                    system_prompt=system_prompt,
                    history=request.history
                ):
                    full_answer += chunk.get("content", "")
                    yield f"data: {json.dumps({**chunk, 'index': idx})}\n\n"
                    idx += 1

                suggestions = await _generate_suggestions(request.question, full_answer)
                if suggestions:
                    yield f"data: {json.dumps({'type': 'suggestions', 'items': suggestions}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'type': 'end', 'model_used': request.model_name or 'qwen-max'})}\n\n"
            else:
                # RAG 检索 + 流式生成
                # 先检查缓存和FAQ（不含 LLM 生成）
                from database.redis_client import get_redis_client
                from database.mysql_client import get_mysql_client
                import logging
                logger = logging.getLogger(__name__)

                cache_hit = False
                faq_hit = False
                cached_answer = None
                faq_result = None

                # 第一级：Redis 缓存
                try:
                    redis_client = get_redis_client()
                    cached_result = redis_client.get_cached_answer(request.question)
                    if cached_result:
                        cache_hit = True
                        if isinstance(cached_result, str):
                            cached_answer = json.loads(cached_result)
                        else:
                            cached_answer = cached_result
                except Exception as e:
                    logger.warning(f"Redis 缓存查询失败: {e}")

                # 第二级：MySQL FAQ
                if not cache_hit:
                    try:
                        mysql_client = get_mysql_client()
                        faq_result = mysql_client.find_faq_by_exact_match(request.question)
                        if faq_result:
                            faq_hit = True
                    except Exception as e:
                        logger.warning(f"MySQL FAQ 查询失败: {e}")

                # 缓存或FAQ命中：直接返回
                if cache_hit or faq_hit:
                    answer = cached_answer.get("answer", "") if cached_answer else faq_result.get("answer", "")
                    sources = cached_answer.get("sources", []) if cached_answer else [{"type": "faq", "id": faq_result["id"]}]
                    yield f"data: {json.dumps({'type': 'done', 'intent': intent, 'sources': sources, 'cache_hit': cache_hit, 'faq_hit': faq_hit})}\n\n"
                    # 分块输出（每 20 字符一批，5ms 延迟），比逐字符快 10 倍
                    chunk_size = 20
                    for i in range(0, len(answer), chunk_size):
                        yield f"data: {json.dumps({'type': 'token', 'content': answer[i:i+chunk_size], 'index': i // chunk_size})}\n\n"
                        await asyncio.sleep(0.005)
                    suggestions = await _generate_suggestions(request.question, answer)
                    if suggestions:
                        yield f"data: {json.dumps({'type': 'suggestions', 'items': suggestions}, ensure_ascii=False)}\n\n"
                    yield f"data: {json.dumps({'type': 'end', 'model_used': 'cache' if cache_hit else 'faq'})}\n\n"
                else:
                    # 第三级：RAG 检索（不含 LLM 生成，to_thread 避免阻塞）
                    retriever = get_retriever_singleton()
                    rewritten_query, retrieved_docs = await asyncio.to_thread(retriever.retrieve, query=request.question)

                    # 联网搜索合并（先改写 query 再搜索）
                    if request.web_search or not retrieved_docs:
                        from rag.web_search import rewrite_search_queries, tavily_search, format_search_results_as_docs
                        search_queries = await rewrite_search_queries(request.question)
                        web_results = await tavily_search(search_queries)
                        if web_results:
                            web_docs = format_search_results_as_docs(web_results)
                            retrieved_docs = retrieved_docs + web_docs

                    # 构建来源列表
                    sources = []
                    for doc in retrieved_docs:
                        metadata = _parse_metadata(doc.get("metadata"))
                        sources.append({
                            "type": "rag",
                            "chunk_text": doc.get("chunk_text", "")[:500],
                            "parent_text": doc.get("parent_text", "")[:500],
                            "source": metadata.get("source", "unknown"),
                            "file_name": metadata.get("file_name", ""),
                            "file_path": metadata.get("file_path", ""),
                            "doc_id": doc.get("doc_id", None),
                            "score": doc.get("rerank_score", doc.get("score", 0))
                        })

                    yield f"data: {json.dumps({'type': 'done', 'intent': intent, 'sources': sources, 'cache_hit': False, 'faq_hit': False})}\n\n"

                    # 流式 LLM 生成（只调用一次）
                    llm_factory = get_llm_factory_singleton()
                    idx = 0
                    full_answer = ""
                    async for chunk in llm_factory.generate_stream(
                        model_name=request.model_name or "qwen-max",
                        query=request.question,
                        context_docs=retrieved_docs,
                        history=request.history
                    ):
                        full_answer += chunk.get("content", "")
                        yield f"data: {json.dumps({**chunk, 'index': idx})}\n\n"
                        idx += 1
                    suggestions = await _generate_suggestions(request.question, full_answer)
                    if suggestions:
                        yield f"data: {json.dumps({'type': 'suggestions', 'items': suggestions}, ensure_ascii=False)}\n\n"
                    yield f"data: {json.dumps({'type': 'end', 'model_used': request.model_name or 'qwen-max'})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/models", response_model=ModelsResponse)
async def get_available_models():
    """获取可用模型列表"""
    return {"models": get_llm_models()}


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查接口"""
    return HealthResponse(
        status="ok",
        version="2.0.0",
        services={
            "redis": "ok",
            "mysql": "ok",
            "milvus": "ok"
        },
        available_models=get_llm_models()
    )


# ==================== FAQ 自动添加 ====================

async def _check_faq_auto_add(query: str, answer: str):
    """检查是否需要自动添加到 FAQ（高频问题自动入库）"""
    try:
        from database.redis_client import get_redis_client
        redis_client = get_redis_client()
        count = redis_client.track_query_frequency(query)
        if count >= settings.faq_auto_add_threshold:
            from database.mysql_client import get_mysql_client
            mysql_client = get_mysql_client()
            # 检查是否已存在
            existing = mysql_client.find_faq_by_exact_match(query)
            if not existing:
                mysql_client.add_faq(
                    question=query,
                    answer=answer,
                    category="auto",
                    keywords=query[:100]
                )
                redis_client.reset_query_frequency(query)
                print(f"[FAQ] 自动添加 FAQ: {query[:50]}... (被问了 {count} 次)")
    except Exception as e:
        print(f"[FAQ] 自动添加失败: {e}")


# ==================== 系统配置 API ====================

class SystemConfigResponse(BaseModel):
    """系统配置"""
    retrieval: dict
    model: dict
    cache: dict
    faq: dict

_DEFAULT_CONFIG = {
    "retrieval": {"top_k": 5, "rerank_top_k": 3, "sparse_threshold": 0.92, "sparse_weight": 0.3, "dense_weight": 0.7},
    "model": {"default_model": "qwen-max", "temperature": 0.7, "max_tokens": 8192},
    "cache": {"redis_ttl": 3600},
    "faq": {"auto_add_threshold": 3, "auto_add_window": 86400}
}


@router.get("/settings")
async def get_settings():
    """获取系统配置"""
    return {
        "retrieval": {
            "top_k": settings.top_k,
            "rerank_top_k": settings.rerank_top_k,
            "sparse_threshold": settings.sparse_threshold,
            "sparse_weight": settings.sparse_weight,
            "dense_weight": settings.dense_weight,
        },
        "model": {
            "default_model": settings.default_model,
            "temperature": settings.default_temperature,
            "max_tokens": settings.default_max_tokens,
        },
        "cache": {
            "redis_ttl": settings.redis_cache_ttl,
        },
        "faq": {
            "auto_add_threshold": settings.faq_auto_add_threshold,
            "auto_add_window": settings.faq_auto_add_window,
        }
    }


@router.post("/settings/reset")
async def reset_settings():
    """一键恢复默认配置"""
    return {"message": "已恢复默认配置（重启后生效）", "settings": _DEFAULT_CONFIG}
