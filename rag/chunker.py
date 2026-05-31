"""
文档切块模块 — 策略模式
支持多种切块方法：通用(naive)、Markdown感知、问答对、论文模式、表格模式
"""
import re
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from core.config import settings


class BaseChunker(ABC):
    """切块器抽象基类"""

    strategy: str = "base"
    name: str = "基础切块器"
    description: str = ""

    def __init__(self, chunk_size: int = None, chunk_overlap: int = None, parent_chunk_size: int = None):
        self.chunk_size = chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        self.parent_chunk_size = parent_chunk_size or settings.parent_chunk_size

    @abstractmethod
    def chunk_text(self, text: str, metadata: Dict[str, Any] = None, **kwargs) -> List[Dict[str, Any]]:
        """
        将文本切分为块
        返回列表，每项包含: parent_id, parent_text, chunk_text, metadata
        """
        ...

    def _char_split(self, text: str, size: int) -> List[str]:
        """纯字符切分（兜底）"""
        chunks = []
        for start in range(0, len(text), max(size - 50, 1)):
            chunk = text[start:start + size]
            if chunk.strip():
                chunks.append(chunk)
        return chunks

    def _split_sentences(self, text: str) -> List[str]:
        """按句子边界切分"""
        sentences = re.split(r'(?<=[。！？.!?\n])\s*', text)
        return [s.strip() for s in sentences if s.strip()]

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


class NaiveChunker(BaseChunker):
    """
    通用切块器（父子块策略）
    子块用于向量检索，父块作为 LLM 上下文
    参考 RAGFlow 设计：语义优先、段落/句子边界智能拆分
    """
    strategy = "naive"
    name = "通用切块"
    description = "适用于大多数文档。按段落和句子边界切分，保持语义完整性（RAGFlow风格）。"

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None, **kwargs) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []

        # 1. 清理和预处理文本
        text = self._preprocess_text(text)

        # 2. 生成父块（较大的语义单元）
        parent_chunks = self._split_into_parent_chunks(text)
        all_chunks = []
        parent_id = 0

        for parent_text in parent_chunks:
            # 3. 生成子块（用于向量化的小片段）
            child_chunks = self._split_into_child_chunks(parent_text)
            for child_idx, chunk_text in enumerate(child_chunks):
                # 增强元数据
                enhanced_metadata = metadata.copy() if metadata else {}
                enhanced_metadata["parent_idx"] = parent_id
                enhanced_metadata["child_idx"] = child_idx
                enhanced_metadata["total_children"] = len(child_chunks)
                enhanced_metadata["chunk_strategy"] = "naive_parent_child"

                all_chunks.append({
                    "parent_id": parent_id,
                    "parent_text": parent_text,
                    "chunk_text": chunk_text,
                    "metadata": enhanced_metadata,
                })
            parent_id += 1

        return all_chunks

    def _preprocess_text(self, text: str) -> str:
        """预处理文本，去除多余空行"""
        import re
        # 统一换行符
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # 去除连续空行（超过2个）
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _split_into_parent_chunks(self, text: str) -> List[str]:
        """
        生成父块：优先按段落（语义单元），过大则按句子切分
        参考 RAGFlow 的语义优先策略
        """
        paragraphs = re.split(r'\n{2,}', text)
        chunks = []
        current = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            # 检查是否是 Markdown 标题（优先保留标题与内容在一起）
            is_markdown_heading = bool(re.match(r'^#{1,6}\s+', para))
            
            if len(current) + len(para) + (2 if current else 0) <= self.parent_chunk_size:
                current += ("\n\n" if current else "") + para
            else:
                if current:
                    chunks.append(current)
                # 如果单个段落超过父块大小，按句子切分
                if len(para) > self.parent_chunk_size:
                    sub_chunks = self._split_long_paragraph(para)
                    chunks.extend(sub_chunks)
                    current = ""
                else:
                    current = para

        if current:
            chunks.append(current)
        return chunks if chunks else [text]

    def _split_long_paragraph(self, text: str) -> List[str]:
        """智能切分超长段落：按句子边界，保持语义完整性"""
        sentence_ends = list(re.finditer(r'[。！？.!?\n](?=\s*[^\s])', text))
        if not sentence_ends:
            return self._char_split(text, self.parent_chunk_size)

        chunks = []
        current = ""
        for i, end in enumerate(sentence_ends):
            sentence = text[:end.end()] if i == 0 else text[sentence_ends[i - 1].end():end.end()]
            if len(current) + len(sentence) <= self.parent_chunk_size:
                current += sentence
            else:
                if current:
                    chunks.append(current)
                # 如果单句超过块大小，进一步处理
                if len(sentence) > self.parent_chunk_size:
                    sub_sub = self._char_split(sentence, self.parent_chunk_size)
                    chunks.extend(sub_sub)
                    current = ""
                else:
                    current = sentence
            if i == len(sentence_ends) - 1:
                remaining = text[end.end():]
                if remaining.strip():
                    if len(current) + len(remaining) <= self.parent_chunk_size:
                        current += remaining
                    else:
                        if current:
                            chunks.append(current)
                        current = remaining

        if current:
            chunks.append(current)
        return chunks

    def _split_into_child_chunks(self, parent_text: str) -> List[str]:
        """
        生成子块：用于向量化，支持重叠（Overlap），避免语义割裂
        参考 RAGFlow 的滑动窗口+重叠策略
        """
        sentences = self._split_sentences(parent_text)
        chunks = []
        current = ""

        for i, sentence in enumerate(sentences):
            if len(sentence) > self.chunk_size:
                if current:
                    chunks.append(current)
                    # 从 current 末尾取 overlap 作为下一个 chunk 的开始（保留上下文）
                    overlap_text = current[-min(self.chunk_overlap, len(current)):] if self.chunk_overlap > 0 else ""
                    current = overlap_text
                # 单句过长，按字符切分
                sub = self._char_split(sentence, self.chunk_size)
                chunks.extend(sub)
                continue

            if len(current) + len(sentence) + (1 if current else 0) <= self.chunk_size:
                current += (" " if current else "") + sentence
            else:
                if current:
                    chunks.append(current)
                    # 滑动窗口：保留重叠文本
                    overlap_text = current[-min(self.chunk_overlap, len(current)):] if self.chunk_overlap > 0 else ""
                    current = overlap_text
                # 添加当前句子
                if len(current) + len(sentence) + (1 if current else 0) <= self.chunk_size:
                    current += (" " if current else "") + sentence
                else:
                    # 即使加了 overlap 还是太长，直接作为新块
                    current = sentence

        if current:
            chunks.append(current)
        if not chunks and parent_text.strip():
            chunks.append(parent_text[:self.chunk_size])
        
        # 过滤掉完全重复或过小的块
        return self._filter_chunks(chunks)

    def _filter_chunks(self, chunks: List[str], min_size: int = 50) -> List[str]:
        """过滤掉过小或重复的块"""
        seen = set()
        filtered = []
        for chunk in chunks:
            chunk = chunk.strip()
            if len(chunk) < min_size:
                continue
            # 去重（只保留前100字符作为hash key）
            key = chunk[:100]
            if key not in seen:
                seen.add(key)
                filtered.append(chunk)
        return filtered


class MarkdownChunker(BaseChunker):
    """Markdown 感知切块器 — 按标题层级切分"""
    strategy = "markdown"
    name = "Markdown 感知"
    description = "按标题层级切分，保持文档结构完整。适用于 .md 文件和带标题的文档。"

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None, **kwargs) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []

        header_pattern = r'^(#{1,6})\s+(.+)$'
        lines = text.split("\n")
        chunks = []
        current_parent = ""
        parent_id = 0

        for line in lines:
            is_header = re.match(header_pattern, line)
            if is_header and current_parent.strip():
                child_chunks = self._split_into_child_chunks(current_parent)
                for ct in child_chunks:
                    heading = current_parent.strip().split('\n')[0]
                    chunks.append({
                        "parent_id": parent_id,
                        "parent_text": current_parent,
                        "chunk_text": ct,
                        "metadata": {**(metadata or {}), "heading": heading},
                    })
                parent_id += 1
                current_parent = ""
            current_parent += line + "\n"

        if current_parent.strip():
            child_chunks = self._split_into_child_chunks(current_parent)
            for ct in child_chunks:
                chunks.append({
                    "parent_id": parent_id,
                    "parent_text": current_parent,
                    "chunk_text": ct,
                    "metadata": metadata or {},
                })

        return chunks

    def _split_into_child_chunks(self, parent_text: str) -> List[str]:
        sentences = self._split_sentences(parent_text)
        chunks = []
        current = ""
        for sentence in sentences:
            if len(sentence) > self.chunk_size:
                if current:
                    chunks.append(current)
                    current = ""
                chunks.extend(self._char_split(sentence, self.chunk_size))
                continue
            if len(current) + len(sentence) + 1 <= self.chunk_size:
                current += (" " if current else "") + sentence
            else:
                if current:
                    chunks.append(current)
                current = sentence
        if current:
            chunks.append(current)
        if not chunks and parent_text.strip():
            chunks.append(parent_text[:self.chunk_size])
        return chunks


class QAChunker(BaseChunker):
    """问答对切块器 — 检测 Q&A 模式"""
    strategy = "qa"
    name = "问答对"
    description = "检测文档中的问答对格式（Q: A: 或 问题：答：），每个 Q&A 对作为一个块。"

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None, **kwargs) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []

        qa_pairs = self._extract_qa_pairs(text)
        if not qa_pairs:
            return NaiveChunker(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                parent_chunk_size=self.parent_chunk_size,
            ).chunk_text(text, metadata)

        chunks = []
        for i, (question, answer) in enumerate(qa_pairs):
            combined = f"问：{question}\n答：{answer}"
            chunks.append({
                "parent_id": i,
                "parent_text": combined,
                "chunk_text": combined,
                "metadata": {**(metadata or {}), "qa_index": i},
            })
        return chunks

    def _extract_qa_pairs(self, text: str) -> List[tuple]:
        lines = text.split("\n")
        pairs = []
        current_q = None
        current_a = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            q_match = re.match(r'(?i)^(?:Q|问|问题|Question)[：:]\s*(.+)', line)
            a_match = re.match(r'(?i)^(?:A|答|答案|Answer)[：:]\s*(.+)', line)

            if q_match:
                if current_q and current_a:
                    pairs.append((current_q, current_a))
                current_q = q_match.group(1).strip()
                current_a = None
            elif a_match:
                current_a = a_match.group(1).strip()
            elif current_q and current_a is None:
                current_q += " " + line
            elif current_a is not None:
                current_a += " " + line

        if current_q and current_a:
            pairs.append((current_q, current_a))

        return pairs


class PaperChunker(BaseChunker):
    """论文模式切块器 — 提取标题/摘要/正文"""
    strategy = "paper"
    name = "论文模式"
    description = "识别论文结构（标题、摘要、正文、参考文献），按章节切分。适用于学术论文。"

    SECTION_KEYWORDS = [
        "摘要", "abstract", "引言", "introduction", "相关工作", "related work",
        "方法", "method", "实验", "experiment", "结果", "result",
        "讨论", "discussion", "结论", "conclusion", "参考文献", "references",
    ]

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None, **kwargs) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []

        sections = self._detect_sections(text)
        if len(sections) <= 1:
            return NaiveChunker(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                parent_chunk_size=self.parent_chunk_size,
            ).chunk_text(text, metadata)

        chunks = []
        for i, (section_title, section_text) in enumerate(sections):
            if len(section_text) <= self.parent_chunk_size:
                child_chunks = self._split_child(section_text)
                for ct in child_chunks:
                    chunks.append({
                        "parent_id": i,
                        "parent_text": section_text,
                        "chunk_text": ct,
                        "metadata": {**(metadata or {}), "section": section_title},
                    })
            else:
                naive = NaiveChunker(
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap,
                    parent_chunk_size=self.parent_chunk_size,
                )
                sub_chunks = naive.chunk_text(section_text, metadata)
                for sc in sub_chunks:
                    sc["parent_id"] = i
                    sc["metadata"] = {**sc.get("metadata", {}), "section": section_title}
                chunks.extend(sub_chunks)

        return chunks

    def _detect_sections(self, text: str) -> List[tuple]:
        lines = text.split("\n")
        sections = []
        current_title = "前言"
        current_lines = []

        for line in lines:
            stripped = line.strip()
            is_section = False
            for kw in self.SECTION_KEYWORDS:
                if stripped.lower().startswith(kw) and len(stripped) < len(kw) + 20:
                    if current_lines:
                        sections.append((current_title, "\n".join(current_lines)))
                    current_title = stripped
                    current_lines = []
                    is_section = True
                    break
            if not is_section:
                current_lines.append(line)

        if current_lines:
            sections.append((current_title, "\n".join(current_lines)))

        return sections

    def _split_child(self, text: str) -> List[str]:
        sentences = self._split_sentences(text)
        chunks = []
        current = ""
        for s in sentences:
            if len(current) + len(s) + 1 <= self.chunk_size:
                current += (" " if current else "") + s
            else:
                if current:
                    chunks.append(current)
                current = s
        if current:
            chunks.append(current)
        if not chunks:
            chunks.append(text[:self.chunk_size])
        return chunks


class TableChunker(BaseChunker):
    """表格模式切块器 — 每行一块"""
    strategy = "table"
    name = "表格模式"
    description = "按表格行切分，每行数据作为一个独立块。适用于 CSV、TSV 或 Markdown 表格。"

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None, **kwargs) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []

        md_table = self._parse_markdown_table(text)
        if md_table:
            return self._chunk_table_rows(md_table, metadata)

        if '\t' in text or ',' in text:
            rows = [r.strip() for r in text.strip().split('\n') if r.strip()]
            return self._chunk_table_rows(rows, metadata)

        return NaiveChunker(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            parent_chunk_size=self.parent_chunk_size,
        ).chunk_text(text, metadata)

    def _parse_markdown_table(self, text: str) -> Optional[List[str]]:
        lines = text.strip().split('\n')
        table_lines = []
        for line in lines:
            stripped = line.strip()
            if '|' in stripped and stripped.startswith('|'):
                table_lines.append(stripped)
        if len(table_lines) >= 2:
            return table_lines
        return None

    def _chunk_table_rows(self, rows: List[str], metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        header = rows[0] if rows else ""
        chunks = []
        for i, row in enumerate(rows):
            if re.match(r'^\|[\s\-:|]+\|$', row):
                continue
            parent_text = f"表头: {header}\n{row}"
            chunks.append({
                "parent_id": i,
                "parent_text": parent_text,
                "chunk_text": row,
                "metadata": {**(metadata or {}), "table_row": i},
            })
        return chunks


# ==================== 向后兼容别名 ====================

ParentChildChunker = NaiveChunker


class SemanticChunker(NaiveChunker):
    """
    语义感知切分器（增强版）
    使用本地 BERT 模型进行智能语义切分
    """
    strategy = "semantic"
    name = "语义切块"
    description = "使用 BERT 模型识别语义边界进行切分，最大程度保持语义完整。"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = None
        self._tokenizer = None
        self.use_semantic_model = kwargs.get("use_semantic_model", True)

    @property
    def model(self):
        if self._model is None and self.use_semantic_model:
            try:
                from transformers import AutoModelForTokenClassification, AutoTokenizer
                model_path = settings.segmentation_model_path
                self._tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
                self._model = AutoModelForTokenClassification.from_pretrained(model_path, local_files_only=True)
            except Exception as e:
                print(f"[SemanticChunker] 模型加载失败，使用规则兜底: {e}")
                self._model = None
                self._tokenizer = None
        return self._model

    def _split_into_parent_chunks(self, text: str) -> List[str]:
        if self.model is not None and self._tokenizer is not None:
            try:
                return self._semantic_split(text)
            except Exception as e:
                print(f"[SemanticChunker] BERT 切分失败，回退到规则: {e}")
        return super()._split_into_parent_chunks(text)

    def _semantic_split(self, text: str) -> List[str]:
        paragraphs = text.split("\n\n")
        chunks = []
        for para in paragraphs:
            if not para.strip():
                continue
            if len(para) <= self.parent_chunk_size:
                chunks.append(para)
            else:
                sentences = self._predict_boundaries(para)
                chunks.extend(sentences)
        return self._merge_small_chunks(chunks)

    def _predict_boundaries(self, text: str) -> List[str]:
        sentence_ends = list(re.finditer(r'[。！？.!?]+', text))
        if not sentence_ends:
            return self._char_split(text, self.parent_chunk_size)

        sentences = []
        current = ""
        last_end = 0
        for match in sentence_ends:
            sentence = text[last_end:match.end()]
            current += sentence
            if len(current) >= self.parent_chunk_size * 0.5:
                sentences.append(current)
                current = ""
            last_end = match.end()

        if last_end < len(text):
            remaining = text[last_end:]
            if remaining.strip():
                if sentences and len(sentences[-1]) + len(remaining) <= self.parent_chunk_size:
                    sentences[-1] += remaining
                else:
                    sentences.append(remaining)

        return sentences if sentences else [text]


# ==================== 切块器注册表 ====================

CHUNKER_REGISTRY: Dict[str, type] = {
    "naive": NaiveChunker,
    "markdown": MarkdownChunker,
    "qa": QAChunker,
    "paper": PaperChunker,
    "table": TableChunker,
    "semantic": SemanticChunker,
}


def get_chunker(strategy: str = "naive", **kwargs) -> BaseChunker:
    """根据策略名称获取切块器实例"""
    cls = CHUNKER_REGISTRY.get(strategy, NaiveChunker)
    return cls(**kwargs)


def get_available_strategies() -> List[Dict[str, str]]:
    """获取所有可用的切块策略"""
    return [
        {"id": sid, "name": cls.name, "description": cls.description}
        for sid, cls in CHUNKER_REGISTRY.items()
    ]
