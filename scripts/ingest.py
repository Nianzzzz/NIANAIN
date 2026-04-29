"""
数据入库脚本
将 data/ 目录下的文档切分、向量化后存入 Milvus
"""
import os
import sys
import json
import time
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import settings
from database.milvus_client import get_milvus_client


def ensure_test_file():
    """确保测试文件存在"""
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)

    test_file = data_dir / "test_rag_concept.md"

    if not test_file.exists():
        print(f"[创建测试文件] {test_file}")
        content = """# RAG 与 Transformer 技术简介

## 什么是 RAG？

RAG（Retrieval-Augmented Generation，检索增强生成）是一种将信息检索与文本生成相结合的技术框架。它的核心思想是：在生成回答之前，先从外部知识库中检索相关信息，然后将检索到的内容作为上下文提供给大语言模型（LLM），从而生成更准确、更可靠的回答。

### RAG 的工作原理

RAG 系统通常包含三个主要组件：

1. **索引（Indexing）**：将文档切分成小块，使用 Embedding 模型将文本转换为向量，存入向量数据库。

2. **检索（Retrieval）**：当用户提问时，将问题也转换为向量，在向量数据库中搜索最相似的文档块。

3. **生成（Generation）**：将检索到的文档块与用户问题一起输入 LLM，生成最终回答。

### RAG 的优势

- **减少幻觉**：LLM 基于检索到的真实内容生成回答，降低编造信息的风险。
- **知识更新**：无需重新训练模型，只需更新知识库即可让模型掌握最新信息。
- **可溯源**：可以展示答案的来源文档，提高可信度。
- **成本效益**：比微调大模型更经济高效。

### RAG 的应用场景

- 企业知识库问答
- 客服机器人
- 文档检索与分析
- 代码助手
- 学术研究辅助

---

## 什么是 Transformer？

Transformer 是一种深度学习架构，由 Google 在 2017 年的论文《Attention Is All You Need》中提出。它彻底改变了自然语言处理（NLP）领域，并成为现代大语言模型（如 GPT、BERT、T5 等）的基础架构。

### Transformer 的核心创新

Transformer 的核心创新是**自注意力机制（Self-Attention）**，它允许模型在处理序列时直接关注序列中的任意位置，而不需要像 RNN 那样按顺序处理。

#### 自注意力机制的关键概念

1. **Query、Key、Value（Q、K、V）**：
   - 将输入向量通过三个不同的线性变换，得到 Query、Key、Value 三个向量
   - Query：表示当前要查询的信息
   - Key：表示被查询信息的关键标识
   - Value：表示实际存储的信息内容

2. **注意力分数计算**：
   - 计算 Query 与所有 Key 的点积，得到相似度分数
   - 通过 Softmax 归一化，得到注意力权重
   - 用权重对 Value 进行加权求和，得到输出

3. **多头注意力（Multi-Head Attention）**：
   - 使用多组独立的 Q、K、V 投影
   - 每组关注不同的特征子空间
   - 最后将多组结果拼接并线性变换

### Transformer 的架构

Transformer 由编码器（Encoder）和解码器（Decoder）两部分组成：

**编码器（Encoder）**：
- 由多个相同的编码器层堆叠而成
- 每层包含多头自注意力和前馈神经网络
- 使用残差连接和层归一化

**解码器（Decoder）**：
- 由多个相同的解码器层堆叠而成
- 每层包含掩码多头自注意力、编码器-解码器注意力和前馈神经网络
- 同样使用残差连接和层归一化

### Transformer 的优势

1. **并行计算**：不像 RNN 需要顺序处理，Transformer 可以并行处理整个序列
2. **长距离依赖**：自注意力机制可以直接建模序列中任意两个位置的关系
3. **可扩展性**：模型规模可以扩展到数十亿甚至数万亿参数
4. **多任务能力**：统一的架构可以应用于翻译、摘要、问答等多种任务

### Transformer 的变体

- **BERT**（Bidirectional Encoder Representations）：仅使用编码器，适合理解任务
- **GPT**（Generative Pre-trained Transformer）：仅使用解码器，适合生成任务
- **T5**（Text-to-Text Transfer Transformer）：编码器-解码器完整结构
- **Vision Transformer（ViT）**：将 Transformer 应用于图像领域

---

## RAG 与 Transformer 的关系

RAG 系统和 Transformer 架构紧密相关：

1. **Embedding 模型**：通常基于 Transformer（如 BERT、BGE）将文本编码为向量
2. **生成模型**：RAG 中的生成器通常是基于 Transformer 的大语言模型（如 GPT、Qwen、Llama）
3. **检索与生成结合**：RAG 扩展了纯 Transformer 生成模型的能力，通过检索外部知识来增强回答的准确性和时效性

现代 RAG 系统通常使用基于 Transformer 的模型作为其核心组件，充分利用 Transformer 强大的语义理解和文本生成能力。

---

*本文档由 NIANAIN 系统自动生成，用于 RAG 知识库测试*
"""
        test_file.write_text(content, encoding='utf-8')
        print(f"[OK] 测试文件创建成功: {test_file}")
    else:
        print(f"[OK] 测试文件已存在: {test_file}")

    return test_file


def load_documents(data_dir: Path):
    """加载文档"""
    documents = []

    # 支持的文件类型
    extensions = ['.md', '.txt', '.pdf']

    for ext in extensions:
        for file_path in data_dir.glob(f'*{ext}'):
            print(f"[加载] {file_path.name}")
            try:
                if ext == '.pdf':
                    # PDF 处理（预留）
                    print(f"  [SKIP] PDF 文件暂不支持: {file_path.name}")
                    continue
                else:
                    # 文本文件
                    content = file_path.read_text(encoding='utf-8')

                documents.append({
                    'source': str(file_path),
                    'filename': file_path.name,
                    'content': content,
                    'doc_type': ext.lstrip('.')
                })
            except Exception as e:
                print(f"  [ERROR] 加载失败: {e}")

    return documents


def semantic_chunk(text: str, model_path: str = None) -> list:
    """
    使用本地 BERT 模型进行语义切分

    返回:
        [{'text': str, 'start': int, 'end': int, 'parent_text': str}]
    """
    from transformers import AutoTokenizer, AutoModelForTokenClassification
    import torch
    import numpy as np

    model_path = model_path or settings.segmentation_model_path

    print(f"  [切分] 使用模型: {model_path}")

    try:
        # 加载分词器和模型（仅使用本地文件）
        tokenizer = AutoTokenizer.from_pretrained(
            model_path,
            local_files_only=True
        )
        model = AutoModelForTokenClassification.from_pretrained(
            model_path,
            local_files_only=True
        )

        # 简单的语义切分：按句子边界 + 滑动窗口
        sentences = text.replace('。', '。|').replace('！', '！|').replace('？', '？|').split('|')
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks = []
        current_chunk = []
        current_length = 0
        max_length = 512
        overlap = 50

        for sentence in sentences:
            sentence_length = len(sentence)

            if current_length + sentence_length > max_length and current_chunk:
                # 保存当前块
                chunk_text = ''.join(current_chunk)
                chunks.append({
                    'text': chunk_text,
                    'start': len(''.join(chunks)) if chunks else 0,
                    'end': len(chunk_text) + (len(''.join(chunks)) if chunks else 0),
                    'parent_text': text[:1024]  # 父块文本（前1024字符）
                })

                # 滑动窗口：保留部分重叠
                overlap_text = ''.join(current_chunk)[-overlap:] if overlap < len(''.join(current_chunk)) else ''.join(current_chunk)
                current_chunk = [overlap_text, sentence]
                current_length = len(overlap_text) + sentence_length
            else:
                current_chunk.append(sentence)
                current_length += sentence_length

        # 处理剩余内容
        if current_chunk:
            chunk_text = ''.join(current_chunk)
            chunks.append({
                'text': chunk_text,
                'start': len(''.join(chunks)) if chunks else 0,
                'end': len(chunk_text) + (len(''.join(chunks)) if chunks else 0),
                'parent_text': text[:1024]
            })

        print(f"  [OK] 切分为 {len(chunks)} 个块")
        return chunks

    except Exception as e:
        print(f"  [WARN] 语义切分失败，使用简单切分: {e}")
        # 降级：简单切分
        return simple_chunk(text)


def simple_chunk(text: str, chunk_size: int = 512, overlap: int = 50) -> list:
    """简单切分（降级方案）"""
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk_text = text[start:end]

        chunks.append({
            'text': chunk_text,
            'start': start,
            'end': end,
            'parent_text': text[start:start+1024]
        })

        start = end - overlap if end < len(text) else end

    print(f"  [OK] 简单切分为 {len(chunks)} 个块")
    return chunks


def embed_chunks(chunks: list, model_path: str = None) -> list:
    """
    使用本地 BGE-M3 模型生成向量
    """
    from sentence_transformers import SentenceTransformer
    import numpy as np

    model_path = model_path or settings.embedding_model_path

    print(f"  [Embedding] 使用模型: {model_path}")

    try:
        # 加载本地模型（严格使用本地路径）
        model = SentenceTransformer(
            model_path,
            device='cpu'
        )

        texts = [chunk['text'] for chunk in chunks]

        print(f"  [Embedding] 编码 {len(texts)} 个文本块...")
        embeddings = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=True,
            batch_size=8
        )

        # 将向量添加到 chunks
        for i, chunk in enumerate(chunks):
            chunk['embedding'] = embeddings[i].tolist()

        print(f"  [OK] 向量生成完成，维度: {embeddings.shape[1]}")
        return chunks

    except Exception as e:
        print(f"  [ERROR] Embedding 失败: {e}")
        raise


def insert_to_milvus(chunks: list, collection_name: str = None):
    """
    将数据插入 Milvus
    """
    from pymilvus import Collection, FieldSchema, CollectionSchema, DataType, utility

    collection_name = collection_name or settings.milvus_collection

    print(f"\n[Milvus] 准备插入到集合: {collection_name}")

    # 获取 Milvus 客户端
    milvus_client = get_milvus_client()

    # 检查集合是否存在
    if not utility.has_collection(collection_name):
        print(f"  [创建] 集合不存在，创建新集合...")

        # 定义字段
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(name="parent_id", dtype=DataType.INT64, description="父块ID"),
            FieldSchema(name="doc_id", dtype=DataType.INT64, description="文档ID"),
            FieldSchema(name="chunk_text", dtype=DataType.VARCHAR, max_length=65535, description="子块文本"),
            FieldSchema(name="parent_text", dtype=DataType.VARCHAR, max_length=65535, description="父块文本"),
            FieldSchema(name="metadata", dtype=DataType.VARCHAR, max_length=4096, description="元数据JSON"),
            FieldSchema(name="child_vector", dtype=DataType.FLOAT_VECTOR, dim=1024, description="子块向量"),
        ]

        schema = CollectionSchema(fields=fields, description="NIANAIN RAG Knowledge Base")
        collection = Collection(name=collection_name, schema=schema)

        # 创建索引
        index_params = {
            "metric_type": "COSINE",
            "index_type": "HNSW",
            "params": {"M": 16, "efConstruction": 200}
        }
        collection.create_index(field_name="child_vector", index_params=index_params)
        print(f"  [OK] 集合创建完成，索引类型: HNSW")
    else:
        collection = Collection(collection_name)
        print(f"  [OK] 使用已有集合")

    # 准备数据
    print(f"  [插入] 准备 {len(chunks)} 条数据...")

    entities = []
    for i, chunk in enumerate(chunks):
        metadata = json.dumps({
            'source': chunk.get('source', 'unknown'),
            'filename': chunk.get('filename', 'unknown'),
            'chunk_index': i,
            'start': chunk.get('start', 0),
            'end': chunk.get('end', 0)
        })

        entities.append({
            'parent_id': i,  # 简化：使用索引作为 parent_id
            'doc_id': chunk.get('doc_id', 0),
            'chunk_text': chunk['text'][:65535],  # 限制长度
            'parent_text': chunk.get('parent_text', '')[:65535],
            'metadata': metadata,
            'child_vector': chunk['embedding']
        })

    # 插入数据
    collection.insert(entities)
    collection.flush()

    print(f"  [OK] 数据插入完成")

    # 加载集合
    collection.load()
    print(f"  [OK] 集合已加载到内存")

    # 统计
    count = collection.num_entities
    print(f"  [统计] 集合总实体数: {count}")


def main():
    """主函数"""
    print("=" * 60)
    print("NIANAIN 数据入库脚本")
    print("=" * 60)

    # Step 1: 确保测试文件存在
    print("\n[Step 1] 检查测试文件...")
    test_file = ensure_test_file()

    # Step 2: 加载文档
    print("\n[Step 2] 加载文档...")
    data_dir = Path("data")
    documents = load_documents(data_dir)

    if not documents:
        print("[ERROR] 没有可处理的文档")
        return 1

    print(f"[OK] 共加载 {len(documents)} 个文档")

    # Step 3: 处理每个文档
    all_chunks = []

    for i, doc in enumerate(documents):
        print(f"\n[处理文档 {i+1}/{len(documents)}] {doc['filename']}")

        # 语义切分
        chunks = semantic_chunk(doc['content'])

        # 添加文档元数据
        for chunk in chunks:
            chunk['source'] = doc['source']
            chunk['filename'] = doc['filename']
            chunk['doc_id'] = i

        all_chunks.extend(chunks)

    print(f"\n[汇总] 共生成 {len(all_chunks)} 个文本块")

    # Step 4: 生成向量
    print("\n[Step 4] 生成向量...")
    try:
        all_chunks = embed_chunks(all_chunks)
    except Exception as e:
        print(f"[ERROR] 向量生成失败: {e}")
        return 1

    # Step 5: 存入 Milvus
    print("\n[Step 5] 存入 Milvus...")
    try:
        insert_to_milvus(all_chunks)
    except Exception as e:
        print(f"[ERROR] Milvus 插入失败: {e}")
        return 1

    print("\n" + "=" * 60)
    print("数据入库成功！")
    print("=" * 60)
    print(f"\n处理统计:")
    print(f"  - 文档数: {len(documents)}")
    print(f"  - 文本块: {len(all_chunks)}")
    print(f"  - 向量维度: 1024")
    print(f"  - 集合名称: {settings.milvus_collection}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
