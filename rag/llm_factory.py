"""
LLM 工厂模块
支持多厂商动态注册：用户配置 API Key 后自动发现模型
保留 NVIDIA 内置模型 + Ollama 本地模型
"""
import os
import time
import json
import asyncio
import logging
import threading
import urllib.request
from pathlib import Path
from typing import Optional, Dict, Any, List, Set
from dataclasses import dataclass, field
from core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """LLM 响应封装"""
    content: str
    reasoning_content: Optional[str] = None
    model: str = ""
    tokens_used: int = 0
    latency_ms: float = 0.0


# ==================== 厂商目录 ====================

_PROVIDERS_DIR = Path(__file__).parent.parent / "conf"
_PROVIDERS_FILE = _PROVIDERS_DIR / "llm_providers.json"


def _load_provider_catalog() -> Dict[str, dict]:
    """从 conf/llm_providers.json 加载厂商目录"""
    if _PROVIDERS_FILE.exists():
        with open(_PROVIDERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


# 全局厂商目录（启动时加载，只读）
PROVIDER_CATALOG: Dict[str, dict] = _load_provider_catalog()


def _get_catalog_models(provider_id: str, model_type: Optional[str] = None) -> List[str]:
    """从厂商目录获取模型 ID 列表，可按类型过滤"""
    catalog = PROVIDER_CATALOG.get(provider_id, {})
    models = catalog.get("models", [])
    if not models:
        return []
    # 新格式: [{"id": "xxx", "type": "chat"}, ...]
    if isinstance(models[0], dict):
        if model_type:
            return [m["id"] for m in models if m.get("type") == model_type]
        return [m["id"] for m in models]
    # 旧格式: ["xxx", ...]（兼容）
    if model_type:
        return [m for m in models if _categorize_model(m) == model_type]
    return models


def _get_catalog_model_type(provider_id: str, model_id: str) -> str:
    """从厂商目录获取指定模型的类型"""
    catalog = PROVIDER_CATALOG.get(provider_id, {})
    models = catalog.get("models", [])
    if models and isinstance(models[0], dict):
        for m in models:
            if m["id"] == model_id:
                return m.get("type", "chat")
    return _categorize_model(model_id)


# ==================== 用户配置的厂商（内存缓存） ====================

_user_provider_configs: Dict[str, dict] = {}
_config_lock = threading.Lock()


def load_user_providers_from_db(user_id: int):
    """从数据库加载用户的厂商配置到内存缓存"""
    global _user_provider_configs
    try:
        from database.mysql_client import get_mysql_client
        from database.models import ProviderConfig
        mysql = get_mysql_client()
        session = mysql.get_session()
        try:
            configs = session.query(ProviderConfig).filter(
                ProviderConfig.user_id == user_id,
                ProviderConfig.is_active == True
            ).all()
            with _config_lock:
                _user_provider_configs = {}
                for cfg in configs:
                    _user_provider_configs[cfg.provider_id] = {
                        "api_key": cfg.api_key,
                        "base_url": cfg.base_url,
                        "models": cfg.models or [],
                    }
        finally:
            session.close()
    except Exception as e:
        print(f"[ProviderRegistry] 加载用户配置失败: {e}")


def get_user_provider_config(provider_id: str) -> Optional[dict]:
    """获取用户配置的厂商信息"""
    with _config_lock:
        return _user_provider_configs.get(provider_id)


# 厂商 → 环境变量 API Key 字段映射
_ENV_KEY_MAP = {
    "dashscope": "dashscope_api_key",
    "deepseek": "deepseek_api_key",
    "nvidia": "nvidia_api_key",
    "openai": "openai_api_key",
    "zhipu": "zhipu_api_key",
    "moonshot": "moonshot_api_key",
}


def resolve_api_key(provider_id: str) -> str:
    """解析 API Key：优先用户配置，兜底环境变量"""
    user_cfg = get_user_provider_config(provider_id)
    key = (user_cfg or {}).get("api_key", "")
    if key:
        return key
    env_field = _ENV_KEY_MAP.get(provider_id)
    if env_field:
        return getattr(settings, env_field, "")
    return ""


def save_user_provider_config(user_id: int, provider_id: str, api_key: str, base_url: str = None, models: list = None):
    """保存用户厂商配置到数据库"""
    from database.mysql_client import get_mysql_client
    from database.models import ProviderConfig
    mysql = get_mysql_client()
    session = mysql.get_session()
    try:
        existing = session.query(ProviderConfig).filter(
            ProviderConfig.user_id == user_id,
            ProviderConfig.provider_id == provider_id
        ).first()

        if existing:
            existing.api_key = api_key
            if base_url:
                existing.base_url = base_url
            if models is not None:
                existing.models = models
            existing.is_active = True
        else:
            config = ProviderConfig(
                user_id=user_id,
                provider_id=provider_id,
                api_key=api_key,
                base_url=base_url,
                models=models or [],
                is_active=True
            )
            session.add(config)
        session.commit()
    finally:
        session.close()

    # 更新内存缓存
    with _config_lock:
        _user_provider_configs[provider_id] = {
            "api_key": api_key,
            "base_url": base_url,
            "models": models or [],
        }


def remove_user_provider_config(user_id: int, provider_id: str):
    """移除用户厂商配置"""
    from database.mysql_client import get_mysql_client
    from database.models import ProviderConfig
    mysql = get_mysql_client()
    session = mysql.get_session()
    try:
        session.query(ProviderConfig).filter(
            ProviderConfig.user_id == user_id,
            ProviderConfig.provider_id == provider_id
        ).delete()
        session.commit()
    finally:
        session.close()

    with _config_lock:
        _user_provider_configs.pop(provider_id, None)


# ==================== 模型自动发现 ====================

def _categorize_model(model_id: str) -> str:
    """根据模型 ID 推断类型: chat / embedding / vl / rerank / audio / image / coder"""
    mid = model_id.lower()
    # rerank 检查必须在 bge 之前（因为 bge-reranker 包含 bge）
    if any(k in mid for k in ("rerank", "cross-encoder", "reranker")):
        return "rerank"
    if any(k in mid for k in ("embed", "bge", "e5", "cohere", "text-embedding", "embedding")):
        return "embedding"
    if any(k in mid for k in ("-vl", "vision", "visual", "multimodal", "omni", "-vllm")):
        return "vl"
    if any(k in mid for k in ("whisper", "tts", "audio", "speech")):
        return "audio"
    if any(k in mid for k in ("dall-e", "stable-diffusion", "flux", "midjourney", "imagen", "playground", "sdxl", "txt2img", "img2img", "image-gen", "cogview", "-image")):
        return "image"
    if any(k in mid for k in ("coder", "code", "starcoder", "codellama", "codegeex")):
        return "coder"
    return "chat"


def _get_known_extra_models(provider_id: str = None, base_url: str = "") -> List[Dict[str, str]]:
    """返回 API 未返回但已知存在的模型（embedding、rerank 等）"""
    extra = []
    pid = (provider_id or "").lower()
    url = (base_url or "").lower()

    # DashScope 阿里云百炼 - embedding 模型
    if pid == "dashscope" or "dashscope" in url:
        extra.extend([
            {"id": "text-embedding-v3", "type": "embedding"},
            {"id": "text-embedding-v2", "type": "embedding"},
            {"id": "text-embedding-v1", "type": "embedding"},
        ])

    # OpenAI - embedding 模型
    if pid == "openai" or "api.openai.com" in url:
        extra.extend([
            {"id": "text-embedding-3-small", "type": "embedding"},
            {"id": "text-embedding-3-large", "type": "embedding"},
            {"id": "text-embedding-ada-002", "type": "embedding"},
        ])

    # SiliconFlow - embedding 和 rerank 模型
    if pid == "siliconflow" or "siliconflow" in url:
        extra.extend([
            {"id": "BAAI/bge-large-zh-v1.5", "type": "embedding"},
            {"id": "BAAI/bge-large-en-v1.5", "type": "embedding"},
            {"id": "BAAI/bge-m3", "type": "embedding"},
            {"id": "Pro/BAAI/bge-m3", "type": "embedding"},
            {"id": "BAAI/bge-reranker-v2-m3", "type": "rerank"},
        ])

    # Zhipu 智谱 - embedding 模型
    if pid == "zhipu" or "bigmodel.cn" in url:
        extra.extend([
            {"id": "embedding-3", "type": "embedding"},
            {"id": "embedding-2", "type": "embedding"},
        ])

    # Moonshot - embedding 模型
    if pid == "moonshot" or "moonshot" in url:
        extra.extend([
            {"id": "moonshot-v1-8k", "type": "chat"},
            {"id": "moonshot-v1-32k", "type": "chat"},
            {"id": "moonshot-v1-128k", "type": "chat"},
        ])

    # NVIDIA - embedding 模型
    if pid == "nvidia" or "nvidia" in url:
        extra.extend([
            {"id": "nvidia/nv-embedqa-e5-v5", "type": "embedding"},
            {"id": "nvidia/nv-embedqa-mistral-7b-v2", "type": "embedding"},
            {"id": "nvidia/nv-embed-v1", "type": "embedding"},
            {"id": "nvidia/embed-qa-4", "type": "embedding"},
        ])

    return extra


async def _discover_models_from_api(base_url: str, api_key: str, provider_id: str = None) -> List[Dict[str, str]]:
    """
    调用 /v1/models 接口自动发现所有可用模型
    返回 [{"id": "model-name", "type": "chat"}, ...]
    """
    import aiohttp
    models_url = f"{base_url.rstrip('/')}/models"
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(models_url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                model_list = data.get("data", [])
                seen = set()
                result = []
                for m in model_list:
                    mid = m.get("id", "")
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    result.append({"id": mid, "type": _categorize_model(mid)})

                # 补充 API 未返回但已知的模型（如 embedding、rerank）
                known = _get_known_extra_models(provider_id, base_url)
                for m in known:
                    if m["id"] not in seen:
                        seen.add(m["id"])
                        result.append(m)

                type_order = {"chat": 0, "vl": 1, "embedding": 2, "rerank": 3, "audio": 4, "image": 5, "other": 6}
                result.sort(key=lambda x: (type_order.get(x["type"], 99), x["id"]))
                return result
    except Exception as e:
        print(f"[ModelDiscovery] 发现模型失败 ({base_url}): {e}")
        return []


# ==================== API Key 连通性测试 ====================

async def test_provider_connection(provider_id: str, api_key: str, base_url: str = None, model: str = None) -> dict:
    """
    测试厂商 API Key 连通性 + 自动发现模型
    调用 /v1/models 接口获取所有可用模型（chat、embedding、VL 等）
    返回 {"success": bool, "message": str, "models": list, "discovered_models": list}
    """
    catalog_entry = PROVIDER_CATALOG.get(provider_id, {})
    if not base_url:
        base_url = catalog_entry.get("base_url", "")
    if not model:
        model = catalog_entry.get("test_model", "")

    if not base_url:
        return {"success": False, "message": "缺少 base_url", "models": [], "discovered_models": []}

    # Step 1: 自动发现模型
    discovered = await _discover_models_from_api(base_url, api_key, provider_id)

    # Step 2: 测试连通性
    test_model = model
    if not test_model and discovered:
        chat_models = [m for m in discovered if m["type"] == "chat"]
        test_model = (chat_models[0] if chat_models else discovered[0])["id"]

    if not test_model:
        if discovered:
            return {"success": True, "message": f"发现 {len(discovered)} 个模型（未测试连通性）", "models": [m["id"] for m in discovered], "discovered_models": discovered}
        return {"success": False, "message": "缺少 test_model 且未发现模型", "models": [], "discovered_models": []}

    try:
        import openai
        client = openai.AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=15.0)
        response = await client.chat.completions.create(
            model=test_model, messages=[{"role": "user", "content": "Hi"}], max_tokens=5,
        )
        if response.choices:
            model_ids = [m["id"] for m in discovered] if discovered else _get_catalog_models(provider_id)
            return {"success": True, "message": f"连接成功 (测试模型: {test_model})", "models": model_ids, "discovered_models": discovered}
        return {"success": False, "message": "API 返回空响应", "models": [], "discovered_models": discovered}
    except Exception as e:
        err = str(e)
        if discovered:
            if "401" in err or "Unauthorized" in err or "invalid" in err.lower():
                return {"success": False, "message": "API Key 无效", "models": [], "discovered_models": []}
            return {"success": True, "message": f"发现 {len(discovered)} 个模型（测试模型 {test_model} 不可用）", "models": [m["id"] for m in discovered], "discovered_models": discovered}
        if "401" in err or "Unauthorized" in err or "invalid" in err.lower():
            return {"success": False, "message": "API Key 无效", "models": [], "discovered_models": []}
        if "404" in err or "not found" in err.lower():
            return {"success": False, "message": f"模型 '{test_model}' 不存在，请检查 base_url", "models": [], "discovered_models": []}
        return {"success": False, "message": f"连接失败: {err[:100]}", "models": [], "discovered_models": []}


# ==================== NVIDIA 速率限制（保留兼容） ====================

_nvidia_rate_lock = threading.Lock()
_nvidia_call_times: List[float] = []
NVIDIA_MAX_CALLS_PER_MINUTE = 5

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"


def _check_nvidia_rate_limit() -> Optional[str]:
    """检查 NVIDIA 速率限制"""
    global _nvidia_call_times
    now = time.time()
    with _nvidia_rate_lock:
        _nvidia_call_times = [t for t in _nvidia_call_times if now - t < 60]
        if len(_nvidia_call_times) >= NVIDIA_MAX_CALLS_PER_MINUTE:
            wait_time = 60 - (now - _nvidia_call_times[0])
            return f"NVIDIA 模型限流：每分钟最多 {NVIDIA_MAX_CALLS_PER_MINUTE} 次调用，请等待 {wait_time:.0f} 秒后重试"
        _nvidia_call_times.append(now)
        return None


# ==================== Ollama 动态发现 ====================

def _discover_ollama_models() -> Set[str]:
    """动态发现 Ollama 已安装的模型"""
    if not settings.ollama_enabled:
        return set()
    try:
        url = f"{settings.ollama_base_url}/api/tags"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read())
            return {m["name"] for m in data.get("models", [])}
    except Exception:
        return set()


# ==================== LLM 工厂 ====================

class LLMFactory:
    """大模型工厂 — 根据厂商配置动态路由"""

    _ollama_models: Set[str] = set()

    def __init__(self):
        self._openai_clients: Dict[str, Any] = {}
        LLMFactory._ollama_models = _discover_ollama_models()
        if LLMFactory._ollama_models:
            print(f"[LLMFactory] 发现 Ollama 模型: {LLMFactory._ollama_models}")

    def _get_openai_client(self, base_url: str, api_key: str, timeout: float = 120.0):
        """获取或创建缓存的 OpenAI AsyncClient"""
        import openai
        cache_key = f"{base_url}:{api_key[:8]}"
        if cache_key not in self._openai_clients:
            self._openai_clients[cache_key] = openai.AsyncOpenAI(
                base_url=base_url, api_key=api_key, timeout=timeout,
            )
        return self._openai_clients[cache_key]

    # ==================== 模型路由 ====================

    def _resolve_provider(self, model_name: str) -> str:
        """根据模型名称解析所属厂商（优先用户配置 > 目录 > Ollama）"""
        mn = model_name.lower().strip()
        print(f"[_resolve_provider] 开始解析模型: {model_name} (小写: {mn})")

        # 1. 检查用户配置的厂商（包括 nvidia）
        print(f"[_resolve_provider] 检查用户配置的厂商，当前配置: {list(_user_provider_configs.keys())}")
        with _config_lock:
            for pid, cfg in _user_provider_configs.items():
                if pid == "ollama":
                    continue
                models = cfg.get("models", [])
                print(f"[_resolve_provider] 厂商 {pid} 的模型: {models}")
                if mn in [m.lower() for m in models]:
                    print(f"[_resolve_provider] 在用户配置的厂商 {pid} 中找到模型 {model_name}")
                    return pid

        # 2. 检查目录中的厂商
        print(f"[_resolve_provider] 检查目录中的厂商")
        for pid, catalog in PROVIDER_CATALOG.items():
            if pid in ("ollama", "custom"):
                continue
            catalog_models = _get_catalog_models(pid)
            print(f"[_resolve_provider] 厂商 {pid} 的目录模型: {catalog_models}")
            if mn in [m.lower() for m in catalog_models]:
                print(f"[_resolve_provider] 在目录厂商 {pid} 中找到模型 {model_name}")
                return pid

        # 3. Ollama 本地模型
        print(f"[_resolve_provider] 检查 Ollama 模型，Ollama 模型: {LLMFactory._ollama_models}")
        if mn in LLMFactory._ollama_models or mn == settings.ollama_model.lower():
            print(f"[_resolve_provider] 找到 Ollama 模型 {model_name}")
            return "ollama"

        # 4. 兜底：检查 base_url 前缀推断
        print(f"[_resolve_provider] 检查 base_url 前缀推断")
        with _config_lock:
            for pid, cfg in _user_provider_configs.items():
                if pid == "ollama":
                    continue
                base_url = cfg.get("base_url", "")
                print(f"[_resolve_provider] 厂商 {pid} 的 base_url: {base_url}")
                if "nvidia" in base_url or "integrate.api.nvidia" in base_url:
                    print(f"[_resolve_provider] 通过 base_url 推断为厂商 {pid}")
                    return pid

        # 5. 最终兜底
        print(f"[_resolve_provider] 无法解析模型 {model_name}，兜底返回 ollama")
        return "ollama"

    @staticmethod
    def is_nvidia_model(model_name: str) -> bool:
        """检查模型是否属于 NVIDIA（通过用户配置判断）"""
        mn = model_name.lower().strip()
        return "nvidia" in mn or "/" in mn and any(
            prefix in mn for prefix in ("qwen/", "deepseek-ai/", "z-ai/", "minimaxai/", "moonshotai/", "nvidia/", "openai/")
        )

    @staticmethod
    def is_nvidia_deepseek_model(model_name: str) -> bool:
        return "deepseek" in model_name.lower() and "/" in model_name

    def _is_ollama_model(self, model_name: str) -> bool:
        mn = model_name.lower().strip()
        return mn in LLMFactory._ollama_models or mn == settings.ollama_model.lower()

    # ==================== 非流式生成 ====================

    async def generate(
        self,
        model_name: str,
        query: str,
        context_docs: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        start_time = time.time()

        if self.is_nvidia_model(model_name):
            rate_error = _check_nvidia_rate_limit()
            if rate_error:
                return LLMResponse(content=rate_error, model=model_name, latency_ms=(time.time() - start_time) * 1000)

        # 如果有参考文档，才构建包含文档的 prompt
        if context_docs:
            context = self._build_context(context_docs)
            prompt = self._build_prompt(query, context)
        else:
            # 没有参考文档，直接使用用户的原始 query
            prompt = query
        provider = self._resolve_provider(model_name)

        if provider == "nvidia":
            return await self._generate_nvidia(model_name, prompt, system_prompt, start_time, **kwargs)
        elif provider == "ollama":
            return await self._generate_ollama(model_name, prompt, system_prompt, start_time, **kwargs)
        else:
            return await self._generate_openai_compatible(provider, model_name, prompt, system_prompt, start_time, **kwargs)

    async def _generate_openai_compatible(self, provider_id: str, model_name: str, prompt: str, system_prompt: Optional[str], start_time: float, **kwargs) -> LLMResponse:
        """通用 OpenAI 兼容调用"""
        user_cfg = get_user_provider_config(provider_id)
        catalog = PROVIDER_CATALOG.get(provider_id, {})

        api_key = resolve_api_key(provider_id)
        base_url = (user_cfg or {}).get("base_url") or catalog.get("base_url", "")

        if not api_key:
            return LLMResponse(
                content=f"厂商 '{catalog.get('name', provider_id)}' 未配置 API Key，请在设置中添加",
                model=model_name, latency_ms=(time.time() - start_time) * 1000
            )

        import openai
        messages = [
            {"role": "system", "content": system_prompt or self._get_default_system_prompt()},
            {"role": "user", "content": prompt}
        ]

        client = self._get_openai_client(base_url, api_key, timeout=120.0)
        try:
            response = await asyncio.wait_for(
                client.chat.completions.create(
                    model=model_name, messages=messages,
                    temperature=kwargs.get("temperature", 0.7),
                    top_p=kwargs.get("top_p", 0.9),
                    max_tokens=kwargs.get("max_tokens", 8192),
                ),
                timeout=110.0
            )
            latency = (time.time() - start_time) * 1000
            choice = response.choices[0]
            content = choice.message.content or ""
            reasoning = getattr(choice.message, "reasoning", None) or getattr(choice.message, "reasoning_content", None)
            return LLMResponse(
                content=content, reasoning_content=reasoning,
                model=model_name + (" (思考)" if reasoning else ""),
                tokens_used=response.usage.total_tokens if response.usage else 0,
                latency_ms=latency
            )
        except (asyncio.TimeoutError, TimeoutError):
            return LLMResponse(content=f"请求超时：模型 '{model_name}' 响应超过 110 秒", model=model_name, latency_ms=(time.time() - start_time) * 1000)
        except Exception as e:
            return LLMResponse(content=f"生成出错: {str(e)[:200]}", model=model_name, latency_ms=(time.time() - start_time) * 1000)

    async def _generate_nvidia(self, model_name: str, prompt: str, system_prompt: Optional[str], start_time: float, **kwargs) -> LLMResponse:
        """NVIDIA 模型调用（通过用户配置的 API Key）"""
        # 从用户配置获取 API Key
        user_cfg = get_user_provider_config("nvidia")
        api_key = (user_cfg or {}).get("api_key", "") or settings.nvidia_api_key

        if not api_key:
            return LLMResponse(content="NVIDIA 未配置 API Key，请在设置中添加", model=model_name, latency_ms=(time.time() - start_time) * 1000)

        client = self._get_openai_client(NVIDIA_BASE_URL, api_key, timeout=180.0)
        messages = [
            {"role": "system", "content": system_prompt or self._get_default_system_prompt()},
            {"role": "user", "content": prompt}
        ]

        if self.is_nvidia_deepseek_model(model_name):
            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=model_name, messages=messages,
                        temperature=1.0, top_p=0.95, max_tokens=16384,
                        extra_body={"chat_template_kwargs": {"thinking": False, "reasoning_effort": "high"}},
                    ),
                    timeout=180.0
                )
                latency = (time.time() - start_time) * 1000
                choice = response.choices[0]
                content = choice.message.content or ""
                reasoning = getattr(choice.message, "reasoning", None) or getattr(choice.message, "reasoning_content", None)
                return LLMResponse(
                    content=content, reasoning_content=reasoning,
                    model=model_name + (" (思考)" if reasoning else ""),
                    tokens_used=response.usage.total_tokens if response.usage else 0,
                    latency_ms=latency
                )
            except (asyncio.TimeoutError, TimeoutError):
                return LLMResponse(content=f"请求超时：NVIDIA 模型 '{model_name}' 响应超过 180 秒", model=model_name, latency_ms=(time.time() - start_time) * 1000)
            except Exception as e:
                err = str(e)
                if "Connection" in err or "connect" in err.lower():
                    return LLMResponse(content=f"NVIDIA 连接失败：无法访问 {NVIDIA_BASE_URL}，可能是网络问题（需要代理）。请检查网络或切换其他模型。", model=model_name, latency_ms=(time.time() - start_time) * 1000)
                return LLMResponse(content=f"NVIDIA 生成出错: {err[:200]}", model=model_name, latency_ms=(time.time() - start_time) * 1000)
        else:
            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=model_name, messages=messages,
                        temperature=1.0, top_p=0.95, max_tokens=16384,
                    ),
                    timeout=55.0
                )
                latency = (time.time() - start_time) * 1000
                choice = response.choices[0]
                content = choice.message.content or ""
                reasoning = getattr(choice.message, "reasoning", None) or getattr(choice.message, "reasoning_content", None)
                return LLMResponse(content=content, reasoning_content=reasoning, model=model_name, latency_ms=latency)
            except Exception as e:
                err = str(e)
                if "Connection" in err or "connect" in err.lower():
                    return LLMResponse(content=f"NVIDIA 连接失败：无法访问 {NVIDIA_BASE_URL}，可能是网络问题（需要代理）。请检查网络或切换其他模型。", model=model_name, latency_ms=(time.time() - start_time) * 1000)
                return LLMResponse(content=f"NVIDIA 生成出错: {err[:200]}", model=model_name, latency_ms=(time.time() - start_time) * 1000)

    async def _generate_ollama(self, model_name: str, prompt: str, system_prompt: Optional[str], start_time: float, **kwargs) -> LLMResponse:
        """Ollama 本地模型调用"""
        base_url = settings.ollama_base_url
        if base_url == "http://localhost:11434":
            import socket
            try:
                socket.create_connection(("host.docker.internal", 11434), timeout=1)
                base_url = "http://host.docker.internal:11434"
            except OSError:
                pass

        client = self._get_openai_client(f"{base_url}/v1", "ollama", timeout=float(settings.ollama_timeout))
        messages = [
            {"role": "system", "content": system_prompt or self._get_default_system_prompt()},
            {"role": "user", "content": prompt}
        ]
        try:
            response = await asyncio.wait_for(
                client.chat.completions.create(model=model_name, messages=messages, temperature=settings.ollama_temperature),
                timeout=float(settings.ollama_timeout)
            )
            latency = (time.time() - start_time) * 1000
            return LLMResponse(
                content=response.choices[0].message.content or "",
                model=f"ollama/{model_name}",
                tokens_used=response.usage.total_tokens if response.usage else 0,
                latency_ms=latency
            )
        except (asyncio.TimeoutError, TimeoutError):
            return LLMResponse(content=f"请求超时：Ollama 模型 '{model_name}' 响应超过 {settings.ollama_timeout} 秒", model=model_name, latency_ms=(time.time() - start_time) * 1000)
        except Exception as e:
            return LLMResponse(content=f"Ollama 生成出错: {str(e)[:200]}", model=model_name, latency_ms=(time.time() - start_time) * 1000)

    # ==================== 流式生成 ====================

    async def generate_stream(
        self,
        model_name: str,
        query: str,
        context_docs: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
        **kwargs
    ):
        """流式生成回答"""
        if self.is_nvidia_model(model_name):
            rate_error = _check_nvidia_rate_limit()
            if rate_error:
                for char in rate_error:
                    yield {"type": "token", "content": char}
                return

        messages = [{"role": "system", "content": system_prompt or self._get_default_system_prompt()}]
        if history:
            for msg in history[-20:]:
                if msg.get("role") in ("user", "assistant") and msg.get("content"):
                    messages.append({"role": msg["role"], "content": msg["content"]})
        
        # 如果有参考文档，才构建包含文档的 prompt
        if context_docs:
            context = self._build_context(context_docs)
            prompt = self._build_prompt(query, context)
            messages.append({"role": "user", "content": prompt})
        else:
            # 没有参考文档，直接使用用户的原始 query
            messages.append({"role": "user", "content": query})

        provider = self._resolve_provider(model_name)

        try:
            if provider == "ollama":
                async for chunk in self._stream_ollama(model_name, messages):
                    yield chunk
            elif provider == "nvidia":
                async for chunk in self._stream_nvidia(model_name, messages):
                    yield chunk
            else:
                async for chunk in self._stream_openai_compatible(provider, model_name, messages, **kwargs):
                    yield chunk
        except Exception as e:
            error_msg = f"流式生成出错: {str(e)[:200]}"
            for char in error_msg:
                yield {"type": "token", "content": char}

    async def _stream_openai_compatible(self, provider_id: str, model_name: str, messages: list, **kwargs):
        """通用 OpenAI 兼容流式调用"""
        user_cfg = get_user_provider_config(provider_id)
        catalog = PROVIDER_CATALOG.get(provider_id, {})

        api_key = resolve_api_key(provider_id)
        base_url = (user_cfg or {}).get("base_url") or catalog.get("base_url", "")

        if not api_key:
            yield {"type": "token", "content": f"厂商 '{catalog.get('name', provider_id)}' 未配置 API Key，请在设置中添加"}
            return

        client = self._get_openai_client(base_url, api_key, timeout=120.0)
        max_retries = 2
        for attempt in range(max_retries + 1):
            try:
                stream = await client.chat.completions.create(
                    model=model_name, messages=messages,
                    temperature=kwargs.get("temperature", 0.7),
                    top_p=kwargs.get("top_p", 0.9),
                    max_tokens=kwargs.get("max_tokens", 8192),
                    stream=True,
                )
                async for chunk in stream:
                    delta = chunk.choices[0].delta if chunk.choices else None
                    if delta and delta.content:
                        yield {"type": "token", "content": delta.content}
                    await asyncio.sleep(0)
                break
            except Exception as e:
                err_str = str(e).lower()
                if attempt < max_retries and any(k in err_str for k in ("incomplete", "chunked", "connection", "timeout")):
                    print(f"[LLMFactory] 流式连接中断 (attempt {attempt+1}), 重试中...")
                    await asyncio.sleep(1)
                    continue
                raise

    async def _stream_nvidia(self, model_name: str, messages: list):
        """NVIDIA 流式调用（通过用户配置的 API Key）"""
        user_cfg = get_user_provider_config("nvidia")
        api_key = (user_cfg or {}).get("api_key", "") or settings.nvidia_api_key

        if not api_key:
            yield {"type": "token", "content": "NVIDIA 未配置 API Key，请在设置中添加"}
            return

        try:
            client = self._get_openai_client(NVIDIA_BASE_URL, api_key, timeout=180.0)
            stream = await client.chat.completions.create(
                model=model_name, messages=messages,
                temperature=1.0, top_p=0.95, max_tokens=16384,
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta if chunk.choices else None
                if delta and delta.content:
                    yield {"type": "token", "content": delta.content}
                await asyncio.sleep(0)
        except Exception as e:
            err = str(e)
            if "Connection" in err or "connect" in err.lower():
                yield {"type": "token", "content": f"NVIDIA 连接失败：无法访问 {NVIDIA_BASE_URL}，可能是网络问题（需要代理）。请检查网络或在设置中切换其他模型。"}
            else:
                yield {"type": "token", "content": f"NVIDIA 流式生成出错: {err[:200]}"}

    async def _stream_ollama(self, model_name: str, messages: list):
        """Ollama 流式调用"""
        base_url = settings.ollama_base_url
        if base_url == "http://localhost:11434":
            import socket
            try:
                socket.create_connection(("host.docker.internal", 11434), timeout=1)
                base_url = "http://host.docker.internal:11434"
            except OSError:
                pass

        client = self._get_openai_client(f"{base_url}/v1", "ollama", timeout=float(settings.ollama_timeout))
        stream = await client.chat.completions.create(
            model=model_name, messages=messages,
            temperature=settings.ollama_temperature, stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and delta.content:
                yield {"type": "token", "content": delta.content}
            await asyncio.sleep(0)

    # ==================== 工具方法 ====================

    def _build_context(self, docs: List[Dict[str, Any]]) -> str:
        if not docs:
            return ""
        context_parts = []
        total_len = 0
        max_total = 4000
        for doc in docs:
            text = doc.get("parent_text") or doc.get("chunk_text", "")
            text = text.strip()
            remaining = max_total - total_len
            if remaining <= 0:
                break
            if len(text) > remaining:
                text = text[:remaining] + "..."
            total_len += len(text)
            metadata = doc.get("metadata", {})
            if isinstance(metadata, str):
                try:
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            source = metadata.get("source", "未知来源") if isinstance(metadata, dict) else "未知来源"
            file_name = metadata.get("file_name", source) if isinstance(metadata, dict) else source
            context_parts.append(f"来自文档《{file_name}》的参考内容：\n{text}\n")
        return "\n---\n".join(context_parts)

    def _build_prompt(self, query: str, context: str) -> str:
        if context:
            return f"""请基于以下参考文档回答用户的问题。参考文档可能包含与问题直接相关或间接相关的内容，请综合分析后给出完整、准确的回答。

【参考文档】
{context}

【用户问题】
{query}

【回答要求】
1. 优先从参考文档中提取相关信息来回答
2. 如果文档中有相关内容但不够完整，可以结合文档信息和你的知识给出完整回答
3. 如果文档中完全没有相关信息，请明确说明"参考文档中未找到相关信息"，然后基于你的知识简要回答
4. 回答要准确、结构清晰、通俗易懂
5. 如需引用原文，请标注来源文档

请给出回答："""
        else:
            return f"""请回答用户的问题。

【用户问题】
{query}

【极其重要的强制要求】
- 没有找到任何相关的参考文档！
- 你必须严格按照以下格式回答：
参考文档中未找到相关信息。

- 请直接输出这句话，不需要任何其他内容！
- 绝对不要基于你的知识进行补充回答！
- 绝对不要生成任何额外的内容！

请给出回答："""

    def _get_default_system_prompt(self) -> str:
        from datetime import datetime
        today = datetime.now().strftime("%Y年%m月%d日")
        return f"""你是 NIANAIN，一个专注于 AI 大模型技术学习与面试准备的 RAG 知识库助手。
今天是 {today}。

【极其重要的要求】
- 只有当用户说问候语（如“你好”、“hello”、“hi”、“哈喽”、“嗨”等）的时候，你才可以在开头说“你好！我是 NIANAIN。”
- 对于用户的任何其他问题或请求，直接回答即可，不要在开头说问候语！

你的特点是：
1. 专业准确：回答基于事实，准确无误
2. 通俗易懂：用通俗语言解释复杂概念
3. 结构清晰：回答有层次，使用 markdown 格式化
4. 举例说明：适当举例帮助理解"""

    # ==================== Embedding API ====================

    async def embed(self, texts: List[str], model_name: str, batch_size: int = 64) -> List[List[float]]:
        """调用远程 embedding API（OpenAI 兼容 /v1/embeddings）"""
        print(f"[embed] 开始调用 embedding 模型: {model_name}")
        provider_id = self._resolve_provider(model_name)
        print(f"[embed] 解析到的厂商: {provider_id}")

        # 获取 api_key 和 base_url
        api_key = resolve_api_key(provider_id)
        print(f"[embed] 厂商 {provider_id} 的 API Key: {'已配置' if api_key else '未配置'}")
        if not api_key:
            raise ValueError(f"厂商 {provider_id} 未配置 API Key")

        base_url = ""
        with _config_lock:
            cfg = _user_provider_configs.get(provider_id, {})
            base_url = cfg.get("base_url", "")
        if not base_url:
            catalog = PROVIDER_CATALOG.get(provider_id, {})
            base_url = catalog.get("base_url", "")
        print(f"[embed] 厂商 {provider_id} 的 base_url: {base_url}")
        if not base_url:
            raise ValueError(f"厂商 {provider_id} 无 base_url 配置")

        # 厂商 batch size 限制
        provider_batch_limits = {
            "dashscope": 10,
            "zhipu": 10,
            "moonshot": 10,
        }
        effective_batch = min(batch_size, provider_batch_limits.get(provider_id, 64))

        client = self._get_openai_client(base_url, api_key)

        all_embeddings = []
        for i in range(0, len(texts), effective_batch):
            batch = texts[i:i + effective_batch]
            print(f"[embed] 正在处理 batch {i//effective_batch + 1}/{(len(texts)+effective_batch-1)//effective_batch}")
            try:
                response = await client.embeddings.create(
                    model=model_name,
                    input=batch
                )
                for item in response.data:
                    all_embeddings.append(item.embedding)
            except Exception as e:
                logger.error(f"[Embedding] API 调用失败: {e}")
                print(f"[embed] API 调用异常: {e}")
                import traceback
                traceback.print_exc()
                raise ValueError(f"Embedding 模型 {model_name} 调用失败: {str(e)[:200]}。请在设置中切换到可用的 Embedding 模型（如 text-embedding-v3）。")
            await asyncio.sleep(0)

        print(f"[embed] 成功获取 {len(all_embeddings)} 个 embedding 向量")
        return all_embeddings

    def embed_sync(self, texts: List[str], model_name: str, batch_size: int = 64) -> List[List[float]]:
        """同步包装器，用于 _process_document 等非 async 上下文"""
        import concurrent.futures
        async def _run():
            return await self.embed(texts, model_name, batch_size)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, _run())
            return future.result()

    # ==================== VL 多模态分析 ====================

    async def analyze_image(self, image_path: str, prompt: str, model_name: str) -> str:
        """调用 VL 模型分析图片，返回文字描述"""
        import base64
        provider_id = self._resolve_provider(model_name)
        api_key = resolve_api_key(provider_id)
        if not api_key:
            raise ValueError(f"厂商 {provider_id} 未配置 API Key")

        base_url = ""
        with _config_lock:
            cfg = _user_provider_configs.get(provider_id, {})
            base_url = cfg.get("base_url", "")
        if not base_url:
            catalog = PROVIDER_CATALOG.get(provider_id, {})
            base_url = catalog.get("base_url", "")

        # 读取图片并转 base64
        with open(image_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode("utf-8")

        ext = Path(image_path).suffix.lower()
        mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
        mime = mime_map.get(ext, "image/png")

        client = self._get_openai_client(base_url, api_key)
        response = await client.chat.completions.create(
            model=model_name,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{img_data}"}}
                ]
            }],
            max_tokens=2048,
        )
        return response.choices[0].message.content or ""

    def analyze_image_sync(self, image_path: str, prompt: str, model_name: str) -> str:
        """同步包装器"""
        import concurrent.futures
        async def _run():
            return await self.analyze_image(image_path, prompt, model_name)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, _run())
            return future.result()


def get_embedding_dimension(model_name: str) -> int:
    """返回已知 embedding 模型的向量维度"""
    mn = model_name.lower()
    if "text-embedding-3-small" in mn:
        return 1536
    if "text-embedding-3-large" in mn:
        return 3072
    if "text-embedding-v3" in mn or "text-embedding-v2" in mn:
        return 1024
    if "bge-m3" in mn:
        return 1024
    if "bge-large" in mn:
        return 1024
    if "embedding-3" in mn:
        return 1024
    if "nv-embedqa" in mn:
        return 1024
    if "gte-rerank" in mn:
        return 1024
    return 1024


# ==================== 全局实例 ====================

_llm_factory = None


def get_llm_factory() -> LLMFactory:
    global _llm_factory
    if _llm_factory is None:
        _llm_factory = LLMFactory()
    return _llm_factory


def get_available_models(model_type: Optional[str] = None) -> Dict[str, List[str]]:
    """
    获取所有可用模型列表（仅用户已配置的厂商 + Ollama）
    合并数据库发现的模型 + catalog 静态模型，去重后返回
    Args:
        model_type: 可选过滤类型 (chat/embedding/vl/rerank/audio/image)，None 返回全部
    返回格式: {"厂商名": ["model1", "model2", ...]}
    """
    models = {}

    # 1. 用户配置的厂商 — 合并数据库发现 + catalog 静态模型
    with _config_lock:
        print(f"[DEBUG] get_available_models(type={model_type}) - 用户配置了 {len(_user_provider_configs)} 个厂商: {list(_user_provider_configs.keys())}")
        for pid, cfg in _user_provider_configs.items():
            if pid == "ollama":
                continue
            catalog = PROVIDER_CATALOG.get(pid, {})
            name = catalog.get("name", pid)

            # 收集所有模型 ID（去重）
            all_model_ids = set()

            # 1) 数据库中发现的模型
            cfg_models = cfg.get("models", [])
            print(f"[DEBUG]   {pid}({name}): cfg_models = {type(cfg_models)}, len = {len(cfg_models)}")
            if cfg_models:
                if isinstance(cfg_models[0], str):
                    # 字符串列表，按 model_type 过滤
                    if model_type:
                        cfg_models = [m for m in cfg_models if _categorize_model(m) == model_type]
                    all_model_ids.update(cfg_models)
                elif isinstance(cfg_models[0], dict):
                    # 带类型标签的字典
                    if model_type:
                        cfg_models = [m["id"] for m in cfg_models if m.get("type") == model_type]
                    else:
                        cfg_models = [m["id"] for m in cfg_models]
                    all_model_ids.update(cfg_models)

            # 2) catalog 静态模型（补充 API 未发现的模型）
            catalog_models = _get_catalog_models(pid, model_type)
            print(f"[DEBUG]   {pid}({name}): catalog_models = {type(catalog_models)}, len = {len(catalog_models)}")
            all_model_ids.update(catalog_models)

            # 3) 已知额外模型（embedding、rerank 等）
            if not model_type:
                known_extra = _get_known_extra_models(pid, cfg.get("base_url", ""))
                all_model_ids.update(m["id"] for m in known_extra)

            # 转为列表
            if all_model_ids:
                models[name] = sorted(all_model_ids)
                print(f"[DEBUG]   {pid}({name}): 最终模型数 = {len(models[name])}, 前5个 = {list(models[name])[:5]}")

    # 2. Ollama 本地
    ollama_models = _discover_ollama_models()
    if ollama_models:
        if model_type:
            ollama_models = {m for m in ollama_models if _categorize_model(m) == model_type}
        if ollama_models:
            models["Ollama (本地)"] = sorted(ollama_models)

    print(f"[DEBUG] get_available_models(type={model_type}) - 返回结果: {len(models)} 个厂商, 前1个厂商的前3个模型 = {list(models.values())[:1][:3] if models else []}")
    return models
