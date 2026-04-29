# Transformer Multi-Head Attention机制详解

## 一、Self-Attention 核心原理

在Transformer架构中，**Self-Attention** 机制负责计算输入特征与自身相关向量之间的相似度。其核心逻辑如下：

### 1. 注意力机制流程
- **输入特征向量**：设输入为 $ \mathbf{x} $，每个特征 $ x_i $ 对应一个向量为 $ \mathbf{x}_i $。
- **查询**：$ \mathbf{Q} = \mathbf{x} \cdot \mathbf{x}^T $
- **键**：$ \mathbf{K} = \mathbf{Q} \cdot \mathbf{x}^T $
- **值**：$ \mathbf{V} = \mathbf{K} \cdot \mathbf{V}^T $
- **输出**：计算 $ \mathbf{Q} \cdot \mathbf{K}^T $ 得到注意力权重，用于加权连接。

### 2. 关键特性
- **并行计算**：每个向量可同时与自身进行相似度计算，效率更高。
- **动态权值生成**：通过 $ \mathbf{Q} \cdot \mathbf{K}^T $ 生成注意力权重，支持语义理解。
- **灵活结构**：可并行处理多个特征，适合处理长序列数据。

---

## 二、Q/K/V 向量构建

在Attention机制中，三个关键向量 $ \mathbf{Q}, \mathbf{K}, \mathbf{V} $ 分别用于：

### 1. Q（Query）
- 输入：$ \mathbf{Q} = \mathbf{x} \cdot \mathbf{x}^T $
- 作用：作为输入向量的查询向量，用于匹配当前特征。

### 2. K（Key）
- 输入：$ \mathbf{K} = \mathbf{Q} \cdot \mathbf{x}^T $
- 作用：将 Query 与自身相关向量进行投影，生成相似度向量。

### 3. V（Value）
- 输入：$ \mathbf{V} = \mathbf{K} \cdot \mathbf{V}^T $
- 作用：计算与 Key 的相关向量，用于后续注意力权重计算。

---

## 三、Scaled Dot-Product Attention 机制

### 1. 缩放问题
在计算注意力分数时，若直接使用点积，可能因数值范围问题导致偏差。例如：
- **原始计算**：$ \mathbf{S}_{\text{raw}} = \mathbf{Q} \cdot \mathbf{K}^T $
- **问题**：若 $ \mathbf{Q}, \mathbf{K} $ 规模过大，点积结果可能超过数值范围，导致模型行为异常。

### 2. 解决方案
引入缩放因子 $ \lambda $ 进行调整：
- 计算注意力分数：$ \mathbf{S}_{\text{scaled}} = \lambda \cdot \mathbf{Q} \cdot \mathbf{K}^T $
- **作用**：统一数值范围，防止训练中的数值异常。

---

## 四、Multi-Head Attention 结构

### 1. 多头设计
每个头（head）独立处理不同语义特征：
- 头1：$ \mathbf{Q}_1 \cdot \mathbf{K}_1^T $
- 头2：$ \mathbf{Q}_2 \cdot \mathbf{K}_2^T $
- ...
- 头N：$ \mathbf{Q}_N \cdot \mathbf{K}_N^T $

### 2. 输出权重
通过 Softmax 计算输出权重：
- $ \mathbf{W} = \text{Softmax}(\mathbf{Q} \cdot \mathbf{K}^T) $
- 加权求和：$ \sum_{i=1}^N \mathbf{W}_i \cdot \mathbf{x}_i $

---

## 五、总结

Self-Attention 通过 Q/K/V 向量实现语义理解，Scaled Dot-Product Attention 解决数值偏差问题，Multi-Head Attention 则通过独立头处理不同特征。这种设计提升了模型对长文本的理解能力，是 Transformer架构的核心创新之一。