"""
LLM 工厂模块
支持多云端模型动态切换：阿里云百炼、DeepSeek、NVIDIA NIM
"""
import time
import asyncio
import threading
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from core.config import settings


@dataclass
class LLMResponse:
    """LLM 响应封装"""
    content: str
    reasoning_content: Optional[str] = None
    model: str = ""
    tokens_used: int = 0
    latency_ms: float = 0.0


# ==================== NVIDIA 速率限制 ====================
_nvidia_rate_lock = threading.Lock()
_nvidia_call_times: List[float] = []
NVIDIA_MAX_CALLS_PER_MINUTE = 5


def _check_nvidia_rate_limit() -> Optional[str]:
    """检查 NVIDIA 速率限制，返回 None 表示通过，否则返回错误信息"""
    global _nvidia_call_times
    now = time.time()
    with _nvidia_rate_lock:
        # 清理一分钟之前的记录
        _nvidia_call_times = [t for t in _nvidia_call_times if now - t < 60]
        if len(_nvidia_call_times) >= NVIDIA_MAX_CALLS_PER_MINUTE:
            wait_time = 60 - (now - _nvidia_call_times[0])
            return f"NVIDIA 模型限流：每分钟最多 {NVIDIA_MAX_CALLS_PER_MINUTE} 次调用，请等待 {wait_time:.0f} 秒后重试"
        _nvidia_call_times.append(now)
        return None


# ==================== NVIDIA 模型提醒 ====================
NVIDIA_WARNING = """⚠️ NVIDIA NIM 模型使用提醒：
• NVIDIA 模型仅支持对话模式，不支持 RAG 上下文检索
• 上下文长度有限，不适合长文档问答
• 每分钟最多调用 5 次"""


class LLMFactory:
    """
    大模型工厂
    根据 model_name 动态实例化不同的云端模型
    """

    # 阿里云百炼支持的模型
    DASHSCOPE_MODELS = {
        "qwen-max", "qwen3-max", "qwen3.5-flash", "qwen3.5-plus",
        "qwen-turbo", "qwen-plus", "qwen-long"
    }

    # DeepSeek 支持的模型（2026.04 更新）
    DEEPSEEK_MODELS = {
        "deepseek-chat",           # 旧版 V3.2（仍可用）
        "deepseek-reasoner",       # 旧版 R1（仍可用）
        "deepseek-v4-flash",       # 新版 V4 Flash（高性价比）
        "deepseek-v4-pro",         # 新版 V4 Pro（旗舰性能）
    }

    # NVIDIA NIM 支持的模型（使用 LangChain ChatNVIDIA）
    NVIDIA_MODELS = {
        "z-ai/glm-5.1",
        "moonshotai/kimi-k2-thinking",
        "kimi-k2.5",
        "minimax-2.7",
        "qwen3.5-122b-a10b",
        "deepseek-v3.2",
        "nvidia/llama-3.1-nemotron-70b-instruct"
    }

    # NVIDIA 托管的 DeepSeek 模型（使用原生 OpenAI 格式，绕过 LangChain）
    NVIDIA_DEEPSEEK_MODELS = {
        "deepseek-ai/deepseek-v4-flash",
        "deepseek-ai/deepseek-v4-pro",
    }

    NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"

    def __init__(self):
        self._clients: Dict[str, Any] = {}

    @staticmethod
    def is_nvidia_model(model_name: str) -> bool:
        """判断是否为 NVIDIA 模型（含 NVIDIA 托管的 DeepSeek）"""
        mn = model_name.lower().strip()
        all_nvidia = LLMFactory.NVIDIA_MODELS | LLMFactory.NVIDIA_DEEPSEEK_MODELS
        return mn in all_nvidia or any(m in mn for m in all_nvidia)

    @staticmethod
    def is_nvidia_deepseek_model(model_name: str) -> bool:
        """判断是否为 NVIDIA 托管的 DeepSeek 模型（使用 OpenAI 格式）"""
        return model_name.lower().strip() in LLMFactory.NVIDIA_DEEPSEEK_MODELS

    @staticmethod
    def is_deepseek_model(model_name: str) -> bool:
        """判断是否为 DeepSeek 模型"""
        return model_name.lower().strip() in LLMFactory.DEEPSEEK_MODELS

    @staticmethod
    def is_dashscope_model(model_name: str) -> bool:
        """判断是否为阿里云百炼模型"""
        return model_name.lower().strip() in LLMFactory.DASHSCOPE_MODELS

    def get_llm(self, model_name: str, **kwargs):
        """
        根据模型名称获取对应的 LLM 实例

        Args:
            model_name: 模型名称
            **kwargs: 额外参数 (temperature, max_tokens 等)

        Returns:
            LLM 实例
        """
        model_name = model_name.lower().strip()

        if model_name in self.DASHSCOPE_MODELS:
            return self._create_dashscope_llm(model_name, **kwargs)
        elif model_name in self.DEEPSEEK_MODELS:
            return self._create_deepseek_llm(model_name, **kwargs)
        elif model_name in self.NVIDIA_DEEPSEEK_MODELS:
            return self._create_nvidia_deepseek_llm(model_name, **kwargs)
        elif model_name in self.NVIDIA_MODELS:
            return self._create_nvidia_llm(model_name, **kwargs)
        else:
            print(f"[LLMFactory] 未知模型 '{model_name}'，默认使用阿里云百炼")
            return self._create_dashscope_llm("qwen-max", **kwargs)

    def _create_dashscope_llm(self, model_name: str, **kwargs):
        """创建阿里云百炼 LLM (OpenAI 兼容模式)"""
        try:
            from langchain_openai import ChatOpenAI

            temperature = kwargs.get("temperature", 0.7)
            max_tokens = kwargs.get("max_tokens", 2048)
            timeout = kwargs.get("timeout", 60)

            llm = ChatOpenAI(
                model=model_name,
                base_url=settings.dashscope_base_url,
                api_key=settings.dashscope_api_key,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                streaming=True,
            )
            print(f"[LLMFactory] 创建阿里云百炼模型: {model_name}")
            return llm

        except Exception as e:
            print(f"[LLMFactory] 创建百炼模型失败: {e}")
            raise

    def _create_deepseek_llm(self, model_name: str, **kwargs):
        """创建 DeepSeek LLM (OpenAI 兼容模式)"""
        try:
            from langchain_openai import ChatOpenAI

            temperature = kwargs.get("temperature", 0.7)
            max_tokens = kwargs.get("max_tokens", 2048)
            timeout = kwargs.get("timeout", 60)

            llm = ChatOpenAI(
                model=model_name,
                base_url=settings.deepseek_base_url,
                api_key=settings.deepseek_api_key,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                streaming=True,
            )
            print(f"[LLMFactory] 创建 DeepSeek 模型: {model_name}")
            return llm

        except Exception as e:
            print(f"[LLMFactory] 创建 DeepSeek 模型失败: {e}")
            raise

    def _create_nvidia_deepseek_llm(self, model_name: str, **kwargs):
        """创建 NVIDIA DeepSeek LLM (原生 OpenAI 格式，绕过 LangChain)"""
        import openai
        client = openai.AsyncOpenAI(
            base_url=self.NVIDIA_BASE_URL,
            api_key=settings.nvidia_api_key,
            timeout=180.0,
        )
        print(f"[LLMFactory] 创建 NVIDIA DeepSeek 模型 (OpenAI): {model_name}")
        return {"client": client, "model": model_name, "type": "openai_nvidia"}

    def _create_nvidia_llm(self, model_name: str, **kwargs):
        """创建 NVIDIA NIM LLM"""
        try:
            from langchain_nvidia_ai_endpoints import ChatNVIDIA

            temperature = kwargs.get("temperature", 1.0)
            max_tokens = kwargs.get("max_tokens", 16384)
            top_p = kwargs.get("top_p", 0.95)

            # 先尝试正常创建，失败则绕过模型验证
            try:
                llm = ChatNVIDIA(
                    model=model_name,
                    api_key=settings.nvidia_api_key,
                    temperature=temperature,
                    top_p=top_p,
                    max_tokens=max_tokens,
                )
            except ValueError as e:
                err_str = str(e)
                if "Multiple candidates" in err_str:
                    print(f"[LLMFactory] NVIDIA 模型冲突，提取可用模型: {model_name}")
                    # 创建不含指定 model 的实例，再手动设置
                    llm = ChatNVIDIA(
                        api_key=settings.nvidia_api_key,
                        temperature=temperature,
                        top_p=top_p,
                        max_tokens=max_tokens,
                    )
                    llm.model = model_name
                else:
                    raise

            print(f"[LLMFactory] 创建 NVIDIA 模型: {model_name}")
            return llm

        except Exception as e:
            print(f"[LLMFactory] 创建 NVIDIA 模型失败: {e}")
            raise

    async def generate(
        self,
        model_name: str,
        query: str,
        context_docs: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """
        生成回答

        Args:
            model_name: 模型名称
            query: 用户问题
            context_docs: 检索到的文档
            system_prompt: 系统提示词
            **kwargs: 额外参数

        Returns:
            LLMResponse 对象
        """
        start_time = time.time()

        # NVIDIA 速率限制检查
        if self.is_nvidia_model(model_name):
            rate_error = _check_nvidia_rate_limit()
            if rate_error:
                return LLMResponse(
                    content=rate_error,
                    model=model_name,
                    latency_ms=(time.time() - start_time) * 1000
                )

        # 构建上下文
        context = self._build_context(context_docs)

        # 构建 prompt
        prompt = self._build_prompt(query, context)

        # NVIDIA DeepSeek 模型：使用原生 OpenAI 格式（绕过 LangChain）
        if self.is_nvidia_deepseek_model(model_name):
            import openai
            import asyncio
            print(f"[LLMFactory] NVIDIA DeepSeek 非流式调用: {model_name}")

            openai_messages = [
                {"role": "system", "content": system_prompt or self._get_default_system_prompt()},
                {"role": "user", "content": prompt}
            ]

            client = openai.AsyncOpenAI(
                base_url=self.NVIDIA_BASE_URL,
                api_key=settings.nvidia_api_key,
                timeout=180.0,
            )

            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=model_name,
                        messages=openai_messages,
                        temperature=1.0,
                        top_p=0.95,
                        max_tokens=16384,
                        extra_body={"chat_template_kwargs": {"thinking": False, "reasoning_effort": "high"}},
                    ),
                    timeout=180.0
                )

                latency = (time.time() - start_time) * 1000
                choice = response.choices[0]
                content = choice.message.content or ""
                reasoning_content = getattr(choice.message, "reasoning", None) or getattr(choice.message, "reasoning_content", None)

                final_model = model_name
                if reasoning_content:
                    final_model = model_name + " (思考)"

                return LLMResponse(
                    content=content,
                    reasoning_content=reasoning_content,
                    model=final_model,
                    tokens_used=response.usage.total_tokens if response.usage else 0,
                    latency_ms=latency
                )

            except (asyncio.TimeoutError, TimeoutError):
                return LLMResponse(
                    content=f"请求超时：模型 '{model_name}'（NVIDIA API）响应时间超过 180 秒，请稍后重试或切换模型。",
                    model=model_name,
                    latency_ms=(time.time() - start_time) * 1000
                )
            except Exception as e:
                error_msg = str(e)
                print(f"[LLMFactory] NVIDIA DeepSeek 生成失败: {error_msg}")
                if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
                    return LLMResponse(
                        content=f"连接超时：模型 '{model_name}' 未能在限定时间内响应，请稍后重试。",
                        model=model_name,
                        latency_ms=(time.time() - start_time) * 1000
                    )
                return LLMResponse(
                    content=f"生成答案时出错: {error_msg}",
                    model=model_name,
                    latency_ms=(time.time() - start_time) * 1000
                )

        # 获取 LLM 实例
        try:
            llm = self.get_llm(model_name, timeout=60, **kwargs)
        except Exception as e:
            return LLMResponse(
                content=f"模型初始化失败: {str(e)}",
                model=model_name,
                latency_ms=(time.time() - start_time) * 1000
            )

        # 构建消息
        messages = []
        if system_prompt:
            messages.append(("system", system_prompt))
        else:
            messages.append(("system", self._get_default_system_prompt()))
        messages.append(("human", prompt))

        try:
            import asyncio
            # 设置超时
            response = await asyncio.wait_for(
                llm.ainvoke(messages), timeout=55.0
            )

            latency = (time.time() - start_time) * 1000

            content = response.content if hasattr(response, 'content') else str(response)

            reasoning_content = None
            if hasattr(response, 'additional_kwargs'):
                reasoning_content = response.additional_kwargs.get('reasoning_content')
            if hasattr(response, 'response_metadata'):
                reasoning_content = reasoning_content or response.response_metadata.get('reasoning_content')

            # NVIDIA 模型标记
            final_model = model_name
            if self.is_nvidia_model(model_name) and reasoning_content:
                final_model = model_name + " (思考)"

            return LLMResponse(
                content=content,
                reasoning_content=reasoning_content,
                model=final_model,
                tokens_used=getattr(response, 'usage_metadata', {}).get('total_tokens', 0) or 0,
                latency_ms=latency
            )

        except (asyncio.TimeoutError, TimeoutError):
            return LLMResponse(
                content=f"请求超时：模型 '{model_name}' 响应时间超过 55 秒，请稍后重试或切换模型。",
                model=model_name,
                latency_ms=(time.time() - start_time) * 1000
            )
        except Exception as e:
            error_msg = str(e)
            print(f"[LLMFactory] 生成失败: {error_msg}")

            if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
                return LLMResponse(
                    content=f"连接超时：模型 '{model_name}' 未能在限定时间内响应，请稍后重试。",
                    model=model_name,
                    latency_ms=(time.time() - start_time) * 1000
                )

            return LLMResponse(
                content=f"生成答案时出错: {error_msg}",
                model=model_name,
                latency_ms=(time.time() - start_time) * 1000
            )

    async def generate_stream(
        self,
        model_name: str,
        query: str,
        context_docs: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        """
        流式生成回答（使用原生 OpenAI 客户端实现真流式）

        Yields:
            dict: {"type": "token"|"reasoning", "content": str}
        """
        # NVIDIA 速率限制检查
        if self.is_nvidia_model(model_name):
            rate_error = _check_nvidia_rate_limit()
            if rate_error:
                for char in rate_error:
                    yield {"type": "token", "content": char}
                return

        # 构建上下文和 prompt
        context = self._build_context(context_docs)
        prompt = self._build_prompt(query, context)

        # 构建消息
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        else:
            messages.append({"role": "system", "content": self._get_default_system_prompt()})
        messages.append({"role": "user", "content": prompt})

        is_nvidia = self.is_nvidia_model(model_name)
        is_nvidia_chat = model_name.lower().strip() in self.NVIDIA_MODELS
        is_nvidia_ds = self.is_nvidia_deepseek_model(model_name)
        is_dashscope = self.is_dashscope_model(model_name)

        try:
            if is_nvidia_chat:
                # NVIDIA 原生模型使用 ChatNVIDIA astream
                llm = self.get_llm(model_name, **kwargs)
                async for chunk in llm.astream(messages):
                    content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                    if content:
                        yield {"type": "token", "content": content}
                        await asyncio.sleep(0)
            elif is_nvidia_ds:
                # NVIDIA DeepSeek 模型：原生 OpenAI 格式流式调用
                # NVIDIA API 自带 stream=True，直接透传即可
                import openai
                print(f"[LLMFactory] NVIDIA DeepSeek 流式调用: {model_name}")

                client = openai.AsyncOpenAI(
                    base_url=self.NVIDIA_BASE_URL,
                    api_key=settings.nvidia_api_key,
                    timeout=180.0,
                )

                stream = await client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=1.0,
                    top_p=0.95,
                    max_tokens=16384,
                    extra_body={"chat_template_kwargs": {"thinking": False, "reasoning_effort": "high"}},
                    stream=True,
                )

                async for chunk in stream:
                    if not getattr(chunk, "choices", None):
                        continue
                    delta = chunk.choices[0].delta if chunk.choices else None
                    if delta and delta.content:
                        yield {"type": "token", "content": delta.content}
                    await asyncio.sleep(0)
            else:
                # DashScope / DeepSeek：使用原生 OpenAI 客户端流式调用
                import openai

                if is_dashscope:
                    base_url = settings.dashscope_base_url
                    api_key = settings.dashscope_api_key
                else:
                    base_url = settings.deepseek_base_url
                    api_key = settings.deepseek_api_key

                client = openai.AsyncOpenAI(
                    base_url=base_url,
                    api_key=api_key,
                    timeout=60.0,
                )

                temperature = kwargs.get("temperature", 0.7)
                max_tokens = kwargs.get("max_tokens", 8192)

                stream = await client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True,
                )

                async for chunk in stream:
                    delta = chunk.choices[0].delta if chunk.choices else None
                    if delta and delta.content:
                        yield {"type": "token", "content": delta.content}
                        await asyncio.sleep(0)

        except Exception as e:
            error_msg = str(e)
            print(f"[LLMFactory] 流式生成失败: {error_msg}")

            if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
                error_msg = f"连接超时：模型 '{model_name}' 未能在限定时间内响应，请稍后重试。"
            else:
                error_msg = f"流式生成出错: {error_msg}"

            for char in error_msg:
                yield {"type": "token", "content": char}

    def _build_context(self, docs: List[Dict[str, Any]]) -> str:
        """构建检索上下文，无文档时返回空字符串"""
        if not docs:
            return ""

        context_parts = []
        for doc in docs:
            text = doc.get("parent_text") or doc.get("chunk_text", "")
            summary = text.strip()[:500]
            if len(text) > 500:
                summary += "..."

            metadata = doc.get("metadata", {})
            if isinstance(metadata, str):
                try:
                    import json
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            source = metadata.get("source", "未知来源") if isinstance(metadata, dict) else "未知来源"
            file_name = metadata.get("file_name", source) if isinstance(metadata, dict) else source

            context_parts.append(f"来自文档《{file_name}》的参考内容：\n{summary}\n")

        return "\n---\n".join(context_parts)

    def _build_prompt(self, query: str, context: str) -> str:
        """构建用户 prompt（有上下文用 RAG 模板，无上下文用对话模板）"""
        if context:
            return f"""基于以下参考文档，回答用户的问题。

【参考文档】
{context}

【用户问题】
{query}

【回答要求】
1. 只基于提供的参考文档回答，不要编造信息
2. 如果文档中没有相关信息，请明确说明
3. 回答要准确、简洁、专业
4. 如需引用原文，请标注来源

请给出回答："""
        else:
            return query

    def _get_default_system_prompt(self) -> str:
        """获取默认系统提示词"""
        return """你是 NIANAIN，一个专注于 AI 大模型技术学习与面试准备的 RAG 知识库助手。

你的特点是：
1. 专业准确：回答基于事实，准确无误
2. 通俗易懂：用通俗语言解释复杂概念
3. 结构清晰：回答有层次，使用 markdown 格式化
4. 举例说明：适当举例帮助理解"""


# 全局工厂实例
_llm_factory = None


def get_llm_factory() -> LLMFactory:
    """获取 LLM 工厂单例"""
    global _llm_factory
    if _llm_factory is None:
        _llm_factory = LLMFactory()
    return _llm_factory


def get_available_models() -> Dict[str, List[str]]:
    """获取可用模型列表"""
    return {
        "阿里云百炼": list(LLMFactory.DASHSCOPE_MODELS),
        "DeepSeek": list(LLMFactory.DEEPSEEK_MODELS),
        "NVIDIA NIM (仅对话)": sorted(LLMFactory.NVIDIA_MODELS | LLMFactory.NVIDIA_DEEPSEEK_MODELS)
    }
