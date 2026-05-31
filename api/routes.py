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
from rag.llm_factory import (
    get_available_models as get_llm_models,
    get_llm_factory,
    LLMResponse,
    PROVIDER_CATALOG,
    load_user_providers_from_db,
    save_user_provider_config,
    remove_user_provider_config,
    test_provider_connection,
    get_user_provider_config,
)
from rag.router import get_intent_router
from rag.retriever import RAGRetriever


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


class ProviderInfo(BaseModel):
    """厂商信息"""
    id: str
    name: str
    icon: str
    description: str
    base_url: str
    configured: bool
    models: List[str] = Field(default_factory=list)


class ConfigureProviderRequest(BaseModel):
    """配置厂商请求"""
    api_key: str = Field(..., min_length=1, description="API Key")
    base_url: Optional[str] = Field(default=None, description="自定义 base_url（可选）")


class DiscoveredModel(BaseModel):
    """发现的模型"""
    id: str
    type: str  # chat / embedding / vl / rerank / audio


class ConfigureProviderResponse(BaseModel):
    """配置厂商响应"""
    success: bool
    message: str
    models: List[str] = Field(default_factory=list)
    discovered_models: List[DiscoveredModel] = Field(default_factory=list)


class TavilyConfigRequest(BaseModel):
    """Tavily 配置请求"""
    api_key: str = Field(..., min_length=1, description="Tavily API Key")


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
    """获取检索器单例（从 KB config 读取 embedding 模型和检索模式设置）"""
    global _retriever
    if _retriever is None:
        embedding_model = None
        retrieval_mode = "hybrid"
        try:
            from database.mysql_client import get_mysql_client
            from database.models import KnowledgeBase, SystemConfig
            session = get_mysql_client().get_session()
            try:
                kb = session.query(KnowledgeBase).first()
                if kb and kb.config:
                    if kb.config.get("embedding_model"):
                        embedding_model = kb.config["embedding_model"]
                        print(f"[Retriever] 使用 KB 配置的 embedding 模型: {embedding_model}")
                configs = session.query(SystemConfig).all()
                for cfg in configs:
                    if cfg.config_key == "retrieval_retrieval_mode":
                        retrieval_mode = cfg.config_value or "hybrid"
                        print(f"[Retriever] 使用检索模式: {retrieval_mode}")
                        break
            finally:
                session.close()
        except Exception as e:
            print(f"[Retriever] 读取 KB 配置失败: {e}")
        try:
            _retriever = RAGRetriever(use_hyde=True, use_rerank=True, embedding_model=embedding_model, retrieval_mode=retrieval_mode)
            print(f"[Retriever] 检索器初始化成功, embedding_model={embedding_model}, retrieval_mode={retrieval_mode}")
        except Exception as e:
            print(f"[Retriever] 初始化检索器失败: {e}")
            import traceback
            traceback.print_exc()
            _retriever = _FallbackRetriever()
    return _retriever


class _FallbackRetriever:
    """当检索器初始化失败时的空壳实现"""
    def retrieve(self, query: str):
        return query, []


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

        # 2. 联网搜索：仅用户主动开启时合并
        if web_search:
            from rag.web_search import tavily_search, format_search_results_as_docs
            try:
                web_results = await asyncio.to_thread(tavily_search, query)
                if web_results:
                    web_docs = format_search_results_as_docs(web_results)
                    retrieved_docs = retrieved_docs + web_docs
                    logger.info(f"RAG + 联网搜索合并：{len(retrieved_docs)} 条")
            except Exception as e:
                logger.warning(f"联网搜索失败: {e}")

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
    load_user_providers_from_db(current_user.id)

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
                web_results = await asyncio.to_thread(tavily_search, request.question)
                if web_results:
                    context_docs = format_search_results_as_docs(web_results)

            llm_factory = get_llm_factory_singleton()
            from datetime import datetime
            today = datetime.now().strftime("%Y年%m月%d日")
            system_prompt = f"""你是 NIANAIN，一个专注于 AI 大模型技术学习与面试准备的 RAG 知识库助手。
今天是 {today}。

【极其重要的要求】
- 只有当用户说问候语（如“你好”、“hello”、“hi”、“哈喽”、“嗨”等）的时候，你才可以在开头说“你好！我是 NIANAIN。”
- 对于用户的任何其他问题或请求，直接回答即可，不要在开头说问候语！

保持友好、专业的语气。"""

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


async def _generate_suggestions(question: str, answer: str, user_id: int) -> list:
    """用轻量模型生成后续学习建议"""
    factory = get_llm_factory_singleton()
    # 从用户配置获取模型，默认 qwen-turbo
    from database.mysql_client import get_mysql_client
    from database.models import KnowledgeBase
    model_name = "qwen-turbo"
    try:
        session = get_mysql_client().get_session()
        kb = session.query(KnowledgeBase).filter(KnowledgeBase.created_by == user_id).first()
        if kb and kb.config and "suggestion_model" in kb.config:
            model_name = kb.config["suggestion_model"]
    finally:
        session.close()
    
    # 尝试多个模型，避免单个模型失败
    models_to_try = [model_name, "qwen-turbo", "deepseek-chat"]
    for m in models_to_try:
        try:
            prompt = SUGGESTION_PROMPT.format(
                question=question[:200],
                answer=answer[:600]
            )
            response = await asyncio.wait_for(
                factory.generate(m, prompt, [], system_prompt="你是一个学习引导助手。只输出JSON数组，不要其他内容。"),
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
        except Exception as e:
            print(f"[Suggestion] 模型 {m} 失败: {e}")
            continue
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
    # 确保加载当前用户的厂商配置（否则 _resolve_provider 会兜底到 Ollama）
    load_user_providers_from_db(current_user.id)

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
                from datetime import datetime
                today = datetime.now().strftime("%Y年%m月%d日")
                system_prompt = f"""你是 NIANAIN，一个专注于 AI 大模型技术学习与面试准备的 RAG 知识库助手。今天是 {today}。保持友好、专业的语气，不要每次都做自我介绍。

回答规则：
1. 如果获取到联网搜索结果，必须基于搜索结果回答，并注明信息的时间范围。引用来源时使用方括号序号如 [1]、[2]，不要直接粘贴网址
2. 如果没有搜索结果或搜索结果为空，明确告知用户"未找到最新的联网搜索结果"，并说明你的知识截止日期，不要编造具体排名或版本号
3. 涉及时间敏感的信息（排名、版本发布等），必须以搜索结果为准，不要使用训练数据中的过时信息"""

                # 联网搜索
                context_docs = []
                sources = []
                if request.web_search:
                    from rag.web_search import tavily_search, format_search_results_as_docs
                    try:
                        web_results = await asyncio.to_thread(tavily_search, request.question)
                        if web_results:
                            context_docs = format_search_results_as_docs(web_results)
                            for r in web_results:
                                sources.append({"type": "web", "file_name": r.get("title", ""), "source": r.get("url", ""), "score": r.get("score", 0)})
                    except Exception as e:
                        import logging
                        logging.getLogger(__name__).warning(f"联网搜索失败: {e}")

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

                suggestions = await _generate_suggestions(request.question, full_answer, current_user.id)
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
                    suggestions = await _generate_suggestions(request.question, answer, current_user.id)
                    if suggestions:
                        yield f"data: {json.dumps({'type': 'suggestions', 'items': suggestions}, ensure_ascii=False)}\n\n"
                    yield f"data: {json.dumps({'type': 'end', 'model_used': 'cache' if cache_hit else 'faq'})}\n\n"
                else:
                    # 第三级：RAG 检索（不含 LLM 生成，to_thread 避免阻塞）
                    retriever = get_retriever_singleton()
                    rewritten_query, retrieved_docs = await asyncio.to_thread(retriever.retrieve, query=request.question)

                    # 联网搜索合并（仅用户主动开启时）
                    if request.web_search:
                        from rag.web_search import tavily_search, format_search_results_as_docs
                        try:
                            web_results = await asyncio.to_thread(tavily_search, request.question)
                            if web_results:
                                web_docs = format_search_results_as_docs(web_results)
                                retrieved_docs = retrieved_docs + web_docs
                        except Exception as e:
                            logger.warning(f"联网搜索失败: {e}")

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

                    # 如果启用了知识库但没有检索到文档，给出提示
                    if request.kb_enabled and len(retrieved_docs) == 0:
                        idx = 0
                        embedding_info = ""
                        try:
                            from database.mysql_client import get_mysql_client
                            from database.models import KnowledgeBase
                            _session = get_mysql_client().get_session()
                            try:
                                _kb = _session.query(KnowledgeBase).first()
                                if _kb and _kb.config:
                                    _em = _kb.config.get("embedding_model", "")
                                    if _em:
                                        embedding_info = f"当前知识库使用 {_em} 切块，请确保检索模型与切块模型一致。"
                            finally:
                                _session.close()
                        except:
                            pass
                        answer = f"知识库中未找到相关内容。{embedding_info}您可以尝试：1. 在右侧「检索模型设置」中切换与知识库一致的 Embedding 模型；2. 调整问题描述；3. 上传更多相关文档。"
                        chunk_size = 20
                        for i in range(0, len(answer), chunk_size):
                            yield f"data: {json.dumps({'type': 'token', 'content': answer[i:i+chunk_size], 'index': idx})}\n\n"
                            idx += 1
                            await asyncio.sleep(0.005)
                        yield f"data: {json.dumps({'type': 'end', 'model_used': 'none'})}\n\n"
                    else:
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
                        suggestions = await _generate_suggestions(request.question, full_answer, current_user.id)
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
async def get_available_models(
    type: Optional[str] = None,
    current_user: User = Depends(get_current_user)
):
    """获取可用模型列表（可选 type 过滤: chat/embedding/vl/rerank/audio）"""
    load_user_providers_from_db(current_user.id)
    models = get_llm_models(type)
    result = {"models": models}
    print(f"[DEBUG] /models?type={type} -> 返回完整 JSON: {result}")
    return result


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
    "retrieval": {"top_k": 5, "rerank_top_k": 3, "sparse_threshold": 0.92, "sparse_weight": 0.3, "dense_weight": 0.7, "retrieval_mode": "hybrid"},
    "model": {"default_model": "qwen-max", "temperature": 0.7, "top_p": 0.9, "max_tokens": 8192},
    "cache": {"redis_ttl": 3600},
    "faq": {"auto_add_threshold": 3, "auto_add_window": 86400}
}


class SystemConfigUpdateRequest(BaseModel):
    """系统配置更新请求"""
    retrieval: Optional[dict] = None
    model: Optional[dict] = None
    cache: Optional[dict] = None
    faq: Optional[dict] = None


@router.get("/settings")
async def get_settings():
    """获取系统配置（优先从数据库读取）"""
    from database.mysql_client import get_mysql_client
    from database.models import SystemConfig

    mysql = get_mysql_client()
    session = mysql.get_session()
    db_configs = {}
    try:
        configs = session.query(SystemConfig).all()
        for cfg in configs:
            db_configs[cfg.config_key] = cfg.config_value
    finally:
        session.close()

    # 辅助函数：从 db_configs 读取值，没有则返回默认值
    def get_val(key, default):
        val = db_configs.get(key)
        if val is None:
            return default
        # 尝试转换类型
        try:
            if isinstance(default, bool):
                return val.lower() in ("true", "1", "yes", "on")
            elif isinstance(default, int):
                return int(val)
            elif isinstance(default, float):
                return float(val)
            else:
                return val
        except:
            return default

    return {
        "retrieval": {
            "top_k": get_val("retrieval_top_k", settings.top_k),
            "rerank_top_k": get_val("retrieval_rerank_top_k", settings.rerank_top_k),
            "sparse_threshold": get_val("retrieval_sparse_threshold", settings.sparse_threshold),
            "sparse_weight": get_val("retrieval_sparse_weight", settings.sparse_weight),
            "dense_weight": get_val("retrieval_dense_weight", settings.dense_weight),
            "retrieval_mode": get_val("retrieval_retrieval_mode", "hybrid"),
        },
        "model": {
            "default_model": get_val("model_default_model", settings.default_model),
            "temperature": get_val("model_temperature", settings.default_temperature),
            "top_p": get_val("model_top_p", getattr(settings, "default_top_p", 0.9)),
            "max_tokens": get_val("model_max_tokens", settings.default_max_tokens),
        },
        "cache": {
            "redis_ttl": get_val("cache_redis_ttl", settings.redis_cache_ttl),
        },
        "faq": {
            "auto_add_threshold": get_val("faq_auto_add_threshold", settings.faq_auto_add_threshold),
            "auto_add_window": get_val("faq_auto_add_window", settings.faq_auto_add_window),
        }
    }


@router.post("/settings")
async def update_settings(request: SystemConfigUpdateRequest):
    """更新系统配置（保存到 system_configs 表）"""
    from database.mysql_client import get_mysql_client
    from database.models import SystemConfig

    mysql = get_mysql_client()
    session = mysql.get_session()
    try:
        configs_to_save = {}

        # 处理 retrieval 配置
        if request.retrieval:
            for k, v in request.retrieval.items():
                configs_to_save[f"retrieval_{k}"] = str(v)
        # 处理 model 配置
        if request.model:
            for k, v in request.model.items():
                configs_to_save[f"model_{k}"] = str(v)
        # 处理 cache 配置
        if request.cache:
            for k, v in request.cache.items():
                configs_to_save[f"cache_{k}"] = str(v)
        # 处理 faq 配置
        if request.faq:
            for k, v in request.faq.items():
                configs_to_save[f"faq_{k}"] = str(v)

        # 更新或插入数据库
        for key, value in configs_to_save.items():
            existing = session.query(SystemConfig).filter(
                SystemConfig.config_key == key
            ).first()
            if existing:
                existing.config_value = value
            else:
                session.add(SystemConfig(
                    config_key=key,
                    config_value=value,
                    description=f"系统配置: {key}"
                ))
        session.commit()

        return {"message": "配置已更新", "settings": request}
    finally:
        session.close()


@router.post("/settings/reset")
async def reset_settings():
    """一键恢复默认配置"""
    return {"message": "已恢复默认配置（重启后生效）", "settings": _DEFAULT_CONFIG}


# ==================== 模型厂商管理 API ====================

@router.get("/providers", response_model=List[ProviderInfo])
async def list_providers(current_user: User = Depends(get_current_user)):
    """获取所有厂商列表 + 配置状态"""
    # 加载用户配置到内存
    load_user_providers_from_db(current_user.id)

    from rag.llm_factory import _get_catalog_models

    providers = []
    for pid, catalog in PROVIDER_CATALOG.items():
        user_cfg = get_user_provider_config(pid)
        configured = user_cfg is not None and bool(user_cfg.get("api_key"))
        models = []
        if configured:
            is_dynamic = catalog.get("dynamic", False)
            if is_dynamic:
                models = user_cfg.get("models", []) or []
            else:
                models = _get_catalog_models(pid)
        providers.append(ProviderInfo(
            id=pid,
            name=catalog.get("name", pid),
            icon=catalog.get("icon", pid),
            description=catalog.get("description", ""),
            base_url=catalog.get("base_url", ""),
            configured=configured,
            models=models,
        ))
    return providers


@router.post("/providers/{provider_id}/configure", response_model=ConfigureProviderResponse)
async def configure_provider(
    provider_id: str,
    request: ConfigureProviderRequest,
    current_user: User = Depends(get_current_user)
):
    """配置厂商 API Key，自动测试连通性 + 发现模型"""
    catalog = PROVIDER_CATALOG.get(provider_id)
    if not catalog:
        raise HTTPException(status_code=404, detail=f"厂商 '{provider_id}' 不存在")

    # 测试连通性
    test_model = catalog.get("test_model", "")
    base_url = request.base_url or catalog.get("base_url", "")
    result = await test_provider_connection(provider_id, request.api_key, base_url, test_model)

    if not result["success"]:
        return ConfigureProviderResponse(success=False, message=result["message"], models=[], discovered_models=[])

    # 静态厂商使用目录中的推荐模型（带类型标签），动态厂商使用发现的模型
    is_dynamic = catalog.get("dynamic", False)
    if is_dynamic:
        models = result.get("models", [])
        discovered_raw = result.get("discovered_models", [])
        discovered_list = [DiscoveredModel(id=m["id"], type=m["type"]) for m in discovered_raw]
    else:
        from rag.llm_factory import _get_catalog_models
        models = _get_catalog_models(provider_id)
        catalog_models_raw = catalog.get("models", [])
        if catalog_models_raw and isinstance(catalog_models_raw[0], dict):
            discovered_list = [DiscoveredModel(id=m["id"], type=m["type"]) for m in catalog_models_raw]
        else:
            discovered_list = [DiscoveredModel(id=m, type="chat") for m in models]

    save_user_provider_config(
        user_id=current_user.id,
        provider_id=provider_id,
        api_key=request.api_key,
        base_url=base_url,
        models=models,
    )

    return ConfigureProviderResponse(
        success=True,
        message=result["message"],
        models=models,
        discovered_models=discovered_list,
    )


@router.delete("/providers/{provider_id}")
async def delete_provider(
    provider_id: str,
    current_user: User = Depends(get_current_user)
):
    """移除厂商配置"""
    catalog = PROVIDER_CATALOG.get(provider_id)
    if not catalog:
        raise HTTPException(status_code=404, detail=f"厂商 '{provider_id}' 不存在")

    remove_user_provider_config(current_user.id, provider_id)
    return {"message": f"已移除厂商 '{catalog.get('name', provider_id)}' 的配置"}


# ==================== Tavily 搜索 API ====================

@router.post("/settings/tavily")
async def save_tavily_config(
    request: TavilyConfigRequest,
    current_user: User = Depends(get_current_user)
):
    """保存 Tavily API Key（存入 system_configs 表）"""
    from database.mysql_client import get_mysql_client
    from database.models import SystemConfig

    mysql = get_mysql_client()
    session = mysql.get_session()
    try:
        existing = session.query(SystemConfig).filter(
            SystemConfig.config_key == "tavily_api_key"
        ).first()

        if existing:
            existing.config_value = request.api_key
            existing.updated_by = current_user.id
        else:
            config = SystemConfig(
                config_key="tavily_api_key",
                config_value=request.api_key,
                description="Tavily 搜索 API Key",
                updated_by=current_user.id,
            )
            session.add(config)
        session.commit()
    finally:
        session.close()

    # 测试连通性
    try:
        from rag.web_search import test_tavily_connection
        connected = await test_tavily_connection()
    except Exception:
        connected = False

    return {"message": "Tavily API Key 已保存", "connected": connected}


@router.get("/settings/tavily/status")
async def get_tavily_status(current_user: User = Depends(get_current_user)):
    """检查 Tavily 是否已配置 + 连通性"""
    from database.mysql_client import get_mysql_client
    from database.models import SystemConfig

    mysql = get_mysql_client()
    session = mysql.get_session()
    try:
        config = session.query(SystemConfig).filter(
            SystemConfig.config_key == "tavily_api_key"
        ).first()
        configured = config is not None and bool(config.config_value)
    finally:
        session.close()

    # 也检查环境变量
    if not configured:
        configured = bool(settings.tavily_api_key)

    connected = False
    if configured:
        try:
            from rag.web_search import test_tavily_connection
            connected = await test_tavily_connection()
        except Exception:
            connected = False

    return {"configured": configured, "connected": connected}
