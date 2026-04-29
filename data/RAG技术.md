# RAG 技术详解

## 1. RAG 概述

RAG（Retrieval-Augmented Generation，检索增强生成）是一种结合检索系统和生成模型的技术。

### 1.1 为什么需要 RAG？

- 解决大模型知识过时问题
- 减少模型幻觉
- 实现知识可更新
- 支持特定领域知识

### 1.2 RAG 架构

```
用户查询 → 检索系统 → 向量数据库
    ↓
上下文 → 生成模型 → 最终答案
```

## 2. 向量检索

### 2.1 稠密向量检索

使用 embedding 模型将文本转换为稠密向量，如：
- BGE-M3
- BAAI/bge-large-zh
- OpenAI text-embedding-ada-002

### 2.2 稀疏向量检索

BM25 是经典的稀疏检索方法：
- 基于词频和逆文档频率
- 无需训练，适合冷启动

### 2.3 混合检索

结合稠密和稀疏检索，提升召回效果：
```
Score = α * dense_score + (1-α) * sparse_score
```

## 3. 向量数据库

### 3.1 Milvus

- 开源向量数据库
- 支持多种索引类型（IVF、HNSW、DiskANN）
- 高性能向量检索

### 3.2 Qdrant

- Rust 实现，高性能
- 支持云原生

### 3.3 Pinecone

- 托管向量数据库
- 易于使用

## 4. 重排序（Rerank）

### 4.1 为什么需要重排序？

向量检索的 top-k 结果可能不够精确，需要进一步精排。

### 4.2 常用模型

- BGE-Reranker-Large
- Cohere Rerank
- Cross-Encoder

## 5. HyDE 技术

### 5.1 原理

HyDE（Hypothetical Document Embedding）通过 LLM 生成假设性文档来改进检索。

### 5.2 流程

1. 使用 LLM 生成问题的假设性回答
2. 将假设性回答向量化
3. 用假设性回答的向量进行检索

## 6. 面试常见问题

### Q1: RAG 的核心挑战？

1. 检索质量：如何召回最相关的文档
2. 切片策略：如何将长文档切分成合适的块
3. 排序优化：如何将最好的结果排在前面
4. 生成质量：如何利用检索结果生成准确答案

### Q2: 如何评估 RAG 系统？

- 检索指标：Recall@K、MRR、NDCG
- 生成指标：BLEU、ROUGE、 faithfulness
- 端到端：人工评估

### Q3: 什么是父子块检索？

- 父块：完整的上下文段落
- 子块：更细粒度的检索单位
- 检索时用子块，输出时用父块