"""
意图识别路由模块
在所有查询最前端加入意图识别，将用户输入分类为：
- chat: 闲聊/打招呼
- faq: 标准问答（指向 Redis/MySQL）
- rag: 复杂专业问题（指向深度检索）
"""
import re
from typing import Literal, Optional
from core.config import settings


# 意图类型定义
IntentType = Literal["chat", "faq", "rag"]


class IntentRouter:
    """
    意图路由器
    使用本地加载的 bert-base-chinese 模型 + 关键词兜底逻辑
    """

    # 闲聊关键词（高优先级）
    CHAT_KEYWORDS = [
        "你好", "您好", "嗨", "hello", "hi", "hey",
        "在吗", "在不在", "忙吗", "累不累",
        "天气", "今天", "怎么样", "好不好",
        "谢谢", "感谢", "辛苦了", "加油",
        "哈哈", "嘿嘿", "哇", "嗯嗯", "好的",
        "介绍", "你是谁", "叫什么", "做什么的",
        "随便聊聊", "聊聊天", "说说话",
    ]

    # FAQ 关键词（中等优先级）
    FAQ_KEYWORDS = [
        "什么是", "什么叫", "解释", "定义",
        "怎么", "如何", "怎样", "哪",
        "区别", "不同", "哪个好", "优势",
        "优点", "缺点", "特点", "特性",
        "步骤", "流程", "方法", "技巧",
        "是什么", "干嘛用的", "用来做", "做啥的",
        "请问", "问一下", "咨询",
    ]

    def __init__(self, use_model: bool = True):
        """
        初始化路由器

        Args:
            use_model: 是否使用 BERT 模型（如果模型加载失败，fallback 到关键词）
        """
        self.use_model = use_model
        self._model = None
        self._tokenizer = None
        self._label_map = {0: "chat", 1: "faq", 2: "rag"}

    @property
    def model(self):
        """懒加载 BERT 模型"""
        if self._model is None and self.use_model:
            try:
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                model_path = settings.intent_model_path
                print(f"[IntentRouter] 加载本地模型: {model_path}")

                # 从本地路径加载，设置 local_files_only 防止下载
                self._tokenizer = AutoTokenizer.from_pretrained(
                    model_path,
                    local_files_only=True
                )
                self._model = AutoModelForSequenceClassification.from_pretrained(
                    model_path,
                    local_files_only=True
                )
                print("[IntentRouter] 模型加载成功")
            except Exception as e:
                print(f"[IntentRouter] 模型加载失败，使用关键词兜底: {e}")
                self._model = None
                self._tokenizer = None

        return self._model

    def predict_intent(self, query: str) -> IntentType:
        """
        预测用户意图

        Args:
            query: 用户输入

        Returns:
            意图类型: chat | faq | rag
        """
        if not query or not query.strip():
            return "chat"

        query = query.strip().lower()

        # 第一步：快速关键词匹配（高精度场景）
        keyword_intent = self._keyword_match(query)
        if keyword_intent:
            return keyword_intent

        # 第二步：使用 BERT 模型（如果可用）
        if self.model is not None and self._tokenizer is not None:
            try:
                return self._model_predict(query)
            except Exception as e:
                print(f"[IntentRouter] 模型预测失败: {e}")

        # 第三步：兜底逻辑
        return self._fallback_predict(query)

    def _keyword_match(self, query: str) -> Optional[IntentType]:
        """关键词快速匹配"""
        # 闲聊关键词优先级最高
        for keyword in self.CHAT_KEYWORDS:
            if keyword in query:
                return "chat"

        # 检查是否是纯问题（FAQ/RAG 边界）
        question_patterns = [
            r"^[一-龥]+[吗呢吧啊]?$",  # 纯中文疑问词
            r"^(what|how|why|when|where|who|which)\s",  # 英文疑问词
            r"[？?]$",  # 以问号结尾
        ]

        for pattern in question_patterns:
            if re.search(pattern, query):
                # 是问题，但不是闲聊，转入 FAQ/RAG
                # 通过问题长度判断复杂度
                if len(query) < 20:
                    return "faq"
                else:
                    return "rag"

        return None

    def _model_predict(self, query: str) -> IntentType:
        """使用 BERT 模型预测"""
        import torch

        # 编码输入
        inputs = self._tokenizer(
            query,
            return_tensors="pt",
            truncation=True,
            max_length=128,
            padding=True
        )

        # 推理
        with torch.no_grad():
            outputs = self._model(**inputs)
            logits = outputs.logits
            pred_id = torch.argmax(logits, dim=1).item()

        return self._label_map.get(pred_id, "rag")

    def _fallback_predict(self, query: str) -> IntentType:
        """
        兜底预测逻辑
        根据 query 特征判断意图
        """
        query_len = len(query)

        # 短查询通常是闲聊或简单 FAQ
        if query_len < 10:
            # 检查是否有专业术语
            if self._contains_tech_terms(query):
                return "rag"
            return "chat"

        # 中等长度
        if query_len < 50:
            if self._contains_tech_terms(query):
                return "rag"
            return "faq"

        # 长查询通常是复杂的 RAG 问题
        return "rag"

    def _contains_tech_terms(self, query: str) -> bool:
        """检查是否包含专业术语"""
        tech_terms = [
            "算法", "模型", "神经网络", "深度学习", "机器学习",
            "transformer", "attention", "embedding", "向量",
            "微调", "训练", "部署", "推理", "优化",
            "参数", "权重", "梯度", "损失函数",
            "bert", "gpt", "llm", "rag",
            "架构", "原理", "机制", "实现",
        ]

        query_lower = query.lower()
        for term in tech_terms:
            if term in query_lower:
                return True

        return False


def get_intent_router() -> IntentRouter:
    """获取意图路由器实例"""
    return IntentRouter()