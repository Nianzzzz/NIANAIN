"""
LLM 生成模块
支持本地 Ollama LLM 和 Anthropic Claude API 双模式
"""
from typing import List, Dict, Any, Optional, Literal
from core.config import settings


class AnswerGenerator:
    def __init__(self, provider: Literal["ollama", "anthropic", "auto"] = "auto", model: str = None, api_key: str = None, max_tokens: int = None):
        self.provider = provider
        self.max_tokens = max_tokens or settings.ollama_timeout
        self._ollama_client = None
        self._anthropic_client = None
        self.ollama_base_url = settings.ollama_base_url
        self.ollama_model = model or settings.ollama_model
        self.ollama_temperature = settings.ollama_temperature
        self.ollama_enabled = settings.ollama_enabled
        self.anthropic_model = model or settings.anthropic_model
        self.anthropic_api_key = api_key or settings.anthropic_api_key
        self.fallback_enabled = settings.llm_fallback_enabled

    @property
    def ollama_client(self):
        if self._ollama_client is None:
            try:
                from langchain_community.llms import Ollama
                self._ollama_client = Ollama(base_url=self.ollama_base_url, model=self.ollama_model, temperature=self.ollama_temperature, timeout=30)
            except Exception as e:
                self._ollama_client = None
        return self._ollama_client

    @property
    def anthropic_client(self):
        if self._anthropic_client is None:
            if not self.anthropic_api_key:
                return None
            try:
                import anthropic
                self._anthropic_client = anthropic.Anthropic(api_key=self.anthropic_api_key)
            except:
                self._anthropic_client = None
        return self._anthropic_client

    def generate(self, query: str, context_docs: List[Dict[str, Any]], system_prompt: str = None) -> str:
        context = self._build_context(context_docs)
        prompt = self._build_prompt(query, context, system_prompt)
        if self.provider == "auto":
            if self.ollama_enabled:
                result = self._generate_ollama(prompt, system_prompt)
                if not result.startswith("抱歉") and "当前 AI 生成服务暂时不可用" not in result:
                    return result
            if self.anthropic_api_key:
                return self._generate_anthropic(prompt, system_prompt)
            return self._extract_answer_from_context(prompt)
        elif self.provider == "ollama":
            return self._generate_ollama(prompt, system_prompt)
        else:
            return self._generate_anthropic(prompt, system_prompt)

    def _generate_ollama(self, prompt: str, system_prompt: str = None) -> str:
        import urllib.request, json, socket
        url = f"{self.ollama_base_url}/api/generate"
        short_prompt = prompt[:1500]
        system = system_prompt or self._get_default_system_prompt()
        payload = {
            "model": self.ollama_model,
            "prompt": short_prompt,
            "system": system,
            "stream": False,
            "options": {"temperature": self.ollama_temperature, "num_predict": 256, "num_ctx": 2048, "num_thread": 4}
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
                return result.get("response", "").strip()
        except Exception as e:
            print(f"[Generator] Ollama 错误: {e}")
            return self._fallback_generate(prompt, system_prompt, str(e))

    def _fallback_generate(self, prompt: str, system_prompt: str = None, error_msg: str = "") -> str:
        if self.anthropic_api_key:
            try:
                return self._generate_anthropic(prompt, system_prompt)
            except:
                pass
        return self._extract_answer_from_context(prompt, error_msg)

    def _generate_anthropic(self, prompt: str, system_prompt: str = None) -> str:
        if self.anthropic_client is None:
            return "Anthropic API 未配置且 Ollama 不可用"
        try:
            response = self.anthropic_client.messages.create(model=self.anthropic_model, max_tokens=self.max_tokens, system=system_prompt or self._get_default_system_prompt(), messages=[{"role": "user", "content": prompt}])
            return response.content[0].text
        except Exception as e:
            return f"生成答案时出错: {str(e)}"

    def _build_context(self, docs: List[Dict[str, Any]]) -> str:
        if not docs:
            return "（无相关上下文）"
        context_parts = []
        for i, doc in enumerate(docs, 1):
            text = doc.get("parent_text") or doc.get("chunk_text", "")
            summary = text.strip()[:200]
            if len(text) > 200:
                summary += "..."
            metadata = doc.get("metadata", {})
            if isinstance(metadata, str):
                try:
                    import json
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            source = metadata.get("source", "未知来源") if isinstance(metadata, dict) else "未知来源"
            context_parts.append(f"【文档 {i}】来源: {source}\n{summary}\n")
        return "\n".join(context_parts)

    def _build_prompt(self, query: str, context: str, system_prompt: str = None) -> str:
        return f"基于以下参考文档，回答用户的问题。\n\n【参考文档】\n{context}\n\n【用户问题】\n{query}\n\n【回答要求】\n1. 只基于提供的参考文档回答，不要编造信息\n2. 如果文档中没有相关信息，请明确说明\n3. 回答要准确、简洁、专业\n4. 如果需要，可以引用文档中的原文\n\n请给出回答："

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

    def _extract_answer_from_context(self, prompt: str, error_msg: str = "") -> str:
        import re
        doc_pattern = r"【文档 \d+】来源: ([^\n]+)\n([^【]+)"
        docs = re.findall(doc_pattern, prompt)
        if docs:
            answer_parts = ["根据知识库中的参考信息：\n"]
            for i, (source, content) in enumerate(docs[:3], 1):
                summary = content.strip()[:300].replace("\n", " ")
                if len(summary) >= 300:
                    summary += "..."
                answer_parts.append(f"{i}. {summary}")
            answer_parts.append("\n（注：当前 LLM 服务暂时不可用，以上是从知识库检索到的相关内容）")
            return "\n".join(answer_parts)
        return f"抱歉，当前 AI 生成服务暂时不可用。请稍后重试。\n技术信息: {error_msg[:100]}"

    async def generate_async(self, query: str, context_docs: List[Dict[str, Any]], system_prompt: str = None) -> str:
        return self.generate(query, context_docs, system_prompt)


class StreamingGenerator(AnswerGenerator):
    def generate_stream(self, query: str, context_docs: List[Dict[str, Any]], system_prompt: str = None):
        if self.provider != "ollama":
            raise NotImplementedError("流式生成仅支持 Ollama")
        if self.ollama_client is None:
            raise RuntimeError("Ollama 客户端未初始化")
        if not context_docs:
            yield "抱歉，我没有找到相关的知识来回答这个问题。"
            return
        context = self._build_context(context_docs)
        prompt = self._build_prompt(query, context, system_prompt)
        full_prompt = self._build_full_prompt(prompt, system_prompt)
        try:
            for chunk in self.ollama_client.stream(full_prompt):
                yield chunk
        except Exception as e:
            yield f"生成答案时出错: {str(e)}"

def get_generator(provider: Literal["ollama", "anthropic"] = "ollama") -> AnswerGenerator:
    return AnswerGenerator(provider=provider)
