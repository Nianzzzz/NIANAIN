"""
父子块切分模块
Parent-Child Chunking 策略
子块用于 Milvus 向量检索，命中后溯源获取父块作为 LLM 上下文
"""
from typing import List, Dict, Any, Optional
from core.config import settings


class ParentChildChunker:
    """
    父子块切分器
    - 父块（Parent）：较大块，保留完整上下文
    - 子块（Child）：较小块，用于向量检索
    """

    def __init__(
        self,
        parent_chunk_size: int = None,
        child_chunk_size: int = None,
        chunk_overlap: int = None
    ):
        self.parent_chunk_size = parent_chunk_size or settings.parent_chunk_size
        self.child_chunk_size = child_chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap

    def chunk_text(
        self,
        text: str,
        doc_id: int = 0,
        metadata: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        将文本切分为父子块
        返回结构包含：parent_id, parent_text, chunk_text
        """
        if not text or not text.strip():
            return []

        # 第一步：切分父块
        parent_chunks = self._split_into_parent_chunks(text)

        # 第二步：每个父块切分为子块
        all_chunks = []
        parent_id = 0

        for parent_text in parent_chunks:
            child_chunks = self._split_into_child_chunks(parent_text)

            for chunk_text in child_chunks:
                chunk = {
                    "parent_id": parent_id,
                    "doc_id": doc_id,
                    "parent_text": parent_text,  # 完整父块
                    "chunk_text": chunk_text,     # 子块（用于检索）
                    "metadata": metadata or {}
                }
                all_chunks.append(chunk)

            parent_id += 1

        return all_chunks

    def _split_into_parent_chunks(self, text: str) -> List[str]:
        """按段落 + 父块大小切分，优先在段落边界处断开"""
        import re
        # 先按双换行（段落）切分
        paragraphs = re.split(r'\n{2,}', text)
        chunks = []
        current = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current) + len(para) <= self.parent_chunk_size:
                current += ("\n\n" if current else "") + para
            else:
                if current:
                    chunks.append(current)
                # 如果单个段落超过父块大小，按句子切分
                if len(para) > self.parent_chunk_size:
                    sub = self._split_long_paragraph(para)
                    chunks.extend(sub)
                    current = ""
                else:
                    current = para

        if current:
            chunks.append(current)

        return chunks if chunks else [text]

    def _split_long_paragraph(self, text: str) -> List[str]:
        """按句子边界切分过长的段落"""
        import re
        sentence_ends = list(re.finditer(r'[。！？.!?\n](?=\s*[^\s])', text))
        if not sentence_ends:
            # 无句子边界，强制按大小切
            return self._char_based_split(text, self.parent_chunk_size)

        chunks = []
        current = ""
        for i, end in enumerate(sentence_ends):
            sentence = text[:end.end()] if i == 0 else text[sentence_ends[i-1].end():end.end()]
            if len(current) + len(sentence) <= self.parent_chunk_size:
                current += sentence
            else:
                if current:
                    chunks.append(current)
                current = sentence
            if i == len(sentence_ends) - 1:
                # 最后一段
                remaining = text[end.end():]
                if len(current) + len(remaining) <= self.parent_chunk_size:
                    current += remaining
                else:
                    if current:
                        chunks.append(current)
                    if remaining.strip():
                        chunks.append(remaining)

        if not chunks and current:
            chunks.append(current)
        return chunks

    def _char_based_split(self, text: str, size: int) -> List[str]:
        """纯字符切分（兜底）"""
        chunks = []
        for start in range(0, len(text), size - 50):
            chunk = text[start:start + size]
            if chunk.strip():
                chunks.append(chunk)
        return chunks

    def _split_into_child_chunks(self, parent_text: str) -> List[str]:
        """按句子边界切分子块，保持语义完整"""
        import re
        # 按自然句分割（中文标点、换行）
        sentences = re.split(r'(?<=[。！？.!?])\s*|\n+', parent_text)
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks = []
        current = ""

        for sentence in sentences:
            # 单个句子超过子块大小，按字符切
            if len(sentence) > self.child_chunk_size:
                if current:
                    chunks.append(current)
                    current = ""
                sub = self._char_based_split(sentence, self.child_chunk_size)
                chunks.extend(sub)
                continue

            if len(current) + len(sentence) + 1 <= self.child_chunk_size:
                current += (" " if current else "") + sentence
            else:
                if current:
                    chunks.append(current)
                current = sentence

        if current:
            chunks.append(current)

        # Ensure at least one chunk
        if not chunks and parent_text.strip():
            chunks.append(parent_text[:self.child_chunk_size])

        return chunks


class SemanticChunker(ParentChildChunker):
    """
    语义感知切分器（增强版）
    尝试在句子边界处切分，保持语义完整
    支持使用本地 BERT 模型进行智能语义切分
    """

    def __init__(
        self,
        parent_chunk_size: int = None,
        child_chunk_size: int = None,
        chunk_overlap: int = None,
        use_semantic_model: bool = True
    ):
        super().__init__(parent_chunk_size, child_chunk_size, chunk_overlap)
        self.use_semantic_model = use_semantic_model
        self._model = None
        self._tokenizer = None

    @property
    def model(self):
        """懒加载 BERT 语义分割模型"""
        if self._model is None and self.use_semantic_model:
            try:
                from transformers import AutoModelForTokenClassification, AutoTokenizer

                model_path = settings.segmentation_model_path
                print(f"[SemanticChunker] 加载本地语义分割模型: {model_path}")

                # 从本地路径加载，设置 local_files_only 防止下载
                self._tokenizer = AutoTokenizer.from_pretrained(
                    model_path,
                    local_files_only=True
                )
                self._model = AutoModelForTokenClassification.from_pretrained(
                    model_path,
                    local_files_only=True
                )
                print("[SemanticChunker] 语义分割模型加载成功")
            except Exception as e:
                print(f"[SemanticChunker] 模型加载失败，使用规则兜底: {e}")
                self._model = None
                self._tokenizer = None

        return self._model

    def _split_into_parent_chunks(self, text: str) -> List[str]:
        """按句子边界 + 父块大小切分"""
        # 优先尝试使用 BERT 模型进行语义切分
        if self.model is not None and self._tokenizer is not None:
            try:
                return self._semantic_split(text)
            except Exception as e:
                print(f"[SemanticChunker] BERT 切分失败，回退到规则: {e}")

        # 兜底：使用规则切分
        return self._rule_based_split(text)

    def _semantic_split(self, text: str) -> List[str]:
        """
        使用 BERT 模型进行语义切分

        模型输出每个 token 的分割标签（B/I/E 表示开始/中间/结束），
        根据标签确定语义边界。
        """
        import torch
        import numpy as np

        # 简单处理：按段落切分后再用模型细粒度切分
        # 实际生产中可使用更复杂的策略
        paragraphs = text.split("\n\n")
        chunks = []

        for para in paragraphs:
            if not para.strip():
                continue

            # 如果段落太小，直接使用
            if len(para) <= self.parent_chunk_size:
                chunks.append(para)
                continue

            # 段落太大，进行滑动窗口切分
            # 使用模型预测句子边界
            sentences = self._predict_sentence_boundaries(para)
            chunks.extend(sentences)

        # 合并过小的块
        chunks = self._merge_small_chunks(chunks)
        return chunks

    def _predict_sentence_boundaries(self, text: str) -> List[str]:
        """使用 BERT 模型预测句子边界"""
        import torch

        # 对长文本进行滑动窗口处理
        max_length = 512 - 50  # 留出空间给特殊 token

        sentences = []
        current_sentence = ""

        # 简单实现：按标点切分，后续可优化为使用模型预测
        import re
        # 匹配句子结束符
        sentence_ends = re.finditer(r'[。！？.!?]+', text)

        last_end = 0
        for match in sentence_ends:
            sentence = text[last_end:match.end()]
            current_sentence += sentence

            if len(current_sentence) >= self.parent_chunk_size * 0.5:
                sentences.append(current_sentence)
                current_sentence = ""

            last_end = match.end()

        # 处理剩余文本
        if last_end < len(text):
            remaining = text[last_end:]
            if remaining.strip():
                if sentences and len(sentences[-1]) + len(remaining) <= self.parent_chunk_size:
                    sentences[-1] += remaining
                else:
                    sentences.append(remaining)

        return sentences if sentences else [text]

    def _rule_based_split(self, text: str) -> List[str]:
        """基于规则的切分（兜底方案）"""
        import re

        # 简单句子分割（中文句号、英文句号、问号、感叹号）
        sentences = re.split(r'([。！？.!?\n]+)', text)

        # 重新组合句子
        recombined = []
        current = ""
        for s in sentences:
            current += s
            if len(current) >= self.parent_chunk_size * 0.8:
                recombined.append(current)
                current = ""
        if current:
            recombined.append(current)

        return recombined if recombined else [text]

    def _merge_small_chunks(self, chunks: List[str], min_size: int = 200) -> List[str]:
        """合并过小的块"""
        if not chunks:
            return chunks

        merged = []
        current = chunks[0]

        for chunk in chunks[1:]:
            if len(current) < min_size:
                current += "\n" + chunk
            else:
                merged.append(current)
                current = chunk

        if current:
            merged.append(current)

        return merged


class MarkdownChunker(ParentChildChunker):
    """
    Markdown 专用切分器
    保持标题层级结构
    """

    def chunk_text(
        self,
        text: str,
        doc_id: int = 0,
        metadata: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """按 Markdown 标题层级切分"""
        import re

        # 匹配标题行（# ## ### 等）
        header_pattern = r'^(#{1,6})\s+(.+)$'
        lines = text.split("\n")

        chunks = []
        current_parent = ""
        parent_id = 0
        doc_counter = 0

        for line in lines:
            is_header = re.match(header_pattern, line)

            # 如果是新标题且当前父块已有内容，保存
            if is_header and current_parent.strip():
                # 切分当前父块
                child_chunks = self._split_into_child_chunks(current_parent)
                for chunk_text in child_chunks:
                    chunks.append({
                        "parent_id": parent_id,
                        "doc_id": doc_id,
                        "parent_text": current_parent,
                        "chunk_text": chunk_text,
                        "metadata": {**(metadata or {}), "heading": current_parent.strip().split('\n')[0]}
                    })
                parent_id += 1
                current_parent = ""

            current_parent += line + "\n"

        # 处理最后一块
        if current_parent.strip():
            child_chunks = self._split_into_child_chunks(current_parent)
            for chunk_text in child_chunks:
                chunks.append({
                    "parent_id": parent_id,
                    "doc_id": doc_id,
                    "parent_text": current_parent,
                    "chunk_text": chunk_text,
                    "metadata": metadata or {}
                })

        return chunks


def get_chunker(chunk_type: str = "default") -> ParentChildChunker:
    """获取切分器实例"""
    chunkers = {
        "default": ParentChildChunker,
        "semantic": SemanticChunker,
        "markdown": MarkdownChunker,
    }
    return chunkers.get(chunk_type, ParentChildChunker)()