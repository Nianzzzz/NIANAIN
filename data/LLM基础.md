# Transformer 模型详解

## 1. Transformer 架构概述

Transformer 是一种基于自注意力机制（Self-Attention）的深度学习架构，由 Vaswani 等人在 2017 年提出。

### 1.1 核心组件

- **编码器（Encoder）**：由 N 个相同的层堆叠，每层包含两个子层
  - 多头自注意力机制（Multi-Head Self-Attention）
  - 位置前馈网络（Position-wise Feed-Forward Network）

- **解码器（Decoder）**：同样由 N 个相同的层堆叠，每层包含三个子层
  - 掩码多头自注意力机制（Masked Multi-Head Self-Attention）
  - 编码器-解码器注意力机制（Encoder-Decoder Attention）
  - 位置前馈网络

### 1.2 注意力机制

Transformer 的核心是缩放点积注意力（Scaled Dot-Product Attention）：

```
Attention(Q, K, V) = softmax(QK^T / sqrt(d_k)) * V
```

其中：
- Q（Query）：查询向量
- K（Key）：键向量
- V（Value）：值向量
- d_k：向量维度

## 2. BERT 模型详解

### 2.1 BERT 概述

BERT（Bidirectional Encoder Representations from Transformers）是 Google 在 2018 年提出的预训练语言模型。

### 2.2 预训练任务

BERT 使用两个预训练任务：

1. **掩码语言模型（MLM）**：随机遮盖 15% 的 tokens，预测被遮盖的词
2. **下一句预测（NSP）**：判断句子 B 是否紧跟句子 A

### 2.3 下游任务微调

BERT 可以通过微调适配各种下游任务：
- 文本分类
- 命名实体识别
- 问答系统
- 句子对关系判断

## 3. GPT 模型系列

### 3.1 GPT-1

- 首个生成式预训练 Transformer
- 任务无关的预训练 + 任务相关的微调

### 3.2 GPT-2

- 零样本学习（Zero-shot Learning）
- 多任务学习能力

### 3.3 GPT-3

- 1750 亿参数
- 少样本学习（Few-shot Learning）
- 上下文学习能力

## 4. 面试常见问题

### Q1: Transformer 与 RNN 的区别？

1. **并行计算**：Transformer 可以并行处理序列，RNN 需要顺序处理
2. **长距离依赖**：Transformer 通过注意力机制直接建模任意距离的依赖，RNN 存在梯度消失问题
3. **计算复杂度**：Transformer O(n^2 * d)，RNN O(n * d^2)

### Q2: 为什么需要多头注意力？

多头注意力允许模型在不同的表示子空间中学习不同类型的信息，比如语法、语义、位置等。

### Q3: 位置编码的作用？

由于 Transformer 没有循环结构，需要通过位置编码注入序列位置信息。常用方法：
- 正弦/余弦位置编码
- 可学习的位置编码