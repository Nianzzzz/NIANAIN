"""
基于本地大模型的数据合成器
直接调用 Ollama API 生成技术面试主题文章
"""
import os
import sys
import time
import json
from datetime import datetime
from pathlib import Path

# 将项目根目录加入路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import settings


# 大模型面试主题列表
INTERVIEW_TOPICS = [
    {
        "filename": "transformer_multihead_attention",
        "title": "Transformer Multi-Head Attention 机制详解",
        "prompt": """请作为一位资深AI技术专家，详细解释Transformer架构中的Multi-Head Attention机制。

请包含以下内容：
1. Self-Attention的基本原理和计算公式
2. Multi-Head Attention的设计动机和优势
3. Query、Key、Value三个向量的作用和来源
4. Scaled Dot-Product Attention的详细过程
5. 多头机制如何实现并行计算
6. 与CNN、RNN相比，Attention机制的优势
7. 实际应用中的注意事项和调优技巧

要求：
- 内容详实，适合面试深度回答
- 包含公式和示意图的文字描述
- 字数在1500-2000字左右
- 结构清晰，使用Markdown格式

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "rag_system_evaluation",
        "title": "RAG系统评估方法与指标",
        "prompt": """请详细阐述如何评估一个RAG（检索增强生成）系统的准确性和效果。

请包含以下内容：
1. RAG系统的核心组成部分回顾
2. 检索阶段的评估指标（Recall@K、MRR、NDCG等）
3. 生成阶段的评估指标（BLEU、ROUGE、BERTScore等）
4. 端到端评估方法（Answer Relevance、Faithfulness等）
5. 人工评估与自动评估的对比
6. RAGAS框架介绍
7. 实际评估中的挑战和最佳实践

要求：
- 理论与实践结合
- 包含具体指标的计算方法
- 字数在1500-2000字左右
- 使用Markdown格式，包含表格和列表

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "document_chunking_strategies",
        "title": "文档切分（Chunking）策略全解析",
        "prompt": """请详细介绍RAG系统中常见的文档切分（Chunking）策略及其适用场景。

请包含以下内容：
1. 为什么需要文档切分？切分对RAG效果的影响
2. 固定长度切分（Fixed-size Chunking）及其优缺点
3. 递归字符切分（Recursive Character Splitting）
4. 基于语义的切分（Semantic Chunking）
5. 基于文档结构的切分（Markdown、HTML、代码等）
6. 父子块（Parent-Child Chunking）策略
7. Agentic Chunking和智能切分最新进展
8. 不同策略的选择建议和实践经验

要求：
- 包含代码示例和配置参数
- 对比不同策略的优劣
- 字数在1500-2000字左右
- Markdown格式，层次分明

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "llm_fine_tuning_methods",
        "title": "大模型微调技术对比：LoRA、QLoRA、Adapter",
        "prompt": """请深入对比当前主流的大模型微调技术。

请包含以下内容：
1. 全量微调（Full Fine-tuning）的挑战
2. LoRA（Low-Rank Adaptation）原理与实现
3. QLoRA（Quantized LoRA）的量化策略
4. Adapter层方法介绍
5. Prefix Tuning和Prompt Tuning简述
6. 各方法在显存占用、训练速度、效果上的对比
7. 实际项目中的选择建议
8. 微调中的常见问题和解决方案

要求：
- 包含原理图解的文字描述
- 提供选择决策流程
- 字数在1500-2000字左右
- Markdown格式

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "vector_database_selection",
        "title": "向量数据库选型指南：Milvus、Pinecone、Chroma对比",
        "prompt": """请详细对比主流向量数据库的特点和适用场景。

请包含以下内容：
1. 向量数据库的核心能力和评估维度
2. Milvus架构特点和优势
3. Pinecone托管服务特点
4. Chroma轻量级方案
5. Weaviate、Qdrant等其他选择
6. 性能对比（召回率、延迟、吞吐量）
7. 部署复杂度与运维成本对比
8. 不同场景下的选型建议

要求：
- 包含架构对比
- 提供选型决策矩阵
- 字数在1500-2000字左右
- Markdown格式

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "prompt_engineering_advanced",
        "title": "高级Prompt Engineering技巧",
        "prompt": """请系统介绍提升大模型输出质量的高级Prompt技巧。

请包含以下内容：
1. Zero-shot、One-shot、Few-shot prompting
2. Chain-of-Thought (CoT) 思维链技术
3. Tree of Thoughts (ToT) 思维树
4. ReAct框架（Reasoning + Acting）
5. Self-Consistency和投票机制
6. 结构化输出与JSON模式
7. Prompt模板化与变量注入
8. 实际案例：复杂任务拆解

要求：
- 每个技巧包含示例Prompt
- 展示效果对比
- 字数在1500-2000字左右
- Markdown格式

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "llm_inference_optimization",
        "title": "大模型推理优化技术",
        "prompt": """请介绍提升大模型推理效率的关键技术。

请包含以下内容：
1. KV Cache机制与优化
2. 量化技术（INT8、INT4、GPTQ、AWQ）
3. 投机采样（Speculative Decoding）
4. 连续批处理（Continuous Batching）
5. PageAttention与vLLM
6. 模型并行与流水线并行
7. 推理服务框架对比（vLLM、TGI、TensorRT-LLM）
8. 延迟与吞吐量的权衡策略

要求：
- 包含技术原理说明
- 提供性能提升数据
- 字数在1500-2000字左右
- Markdown格式

请直接输出文章内容，不需要额外的开场白或结束语。"""
    },
    {
        "filename": "agent_design_patterns",
        "title": "AI Agent设计模式与架构",
        "prompt": """请系统介绍AI Agent的设计模式和架构方案。

请包含以下内容：
1. Agent的核心概念和组成要素
2. ReAct模式详解
3. Plan-and-Execute模式
4. Multi-Agent协作架构
5. Tool Use与Function Calling
6. Memory管理：短期与长期记忆
7. 反思与自我改进机制
8. LangChain、AutoGPT等框架对比

要求：
- 包含架构图的文字描述
- 提供设计决策建议
- 字数在1500-2000字左右
- Markdown格式

请直接输出文章内容，不需要额外的开场白或结束语。"""
    }
]


def generate_with_ollama(prompt: str, model: str = None, timeout: int = 300) -> str:
    """
    使用Ollama生成文本

    Args:
        prompt: 提示词
        model: 模型名称，默认使用配置中的模型
        timeout: 超时时间（秒）

    Returns:
        生成的文本
    """
    import urllib.request
    import urllib.error

    model = model or settings.ollama_model
    url = f"{settings.ollama_base_url}/api/generate"

    data = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "num_ctx": 4096
        }
    }).encode('utf-8')

    req = urllib.request.Request(
        url,
        data=data,
        headers={'Content-Type': 'application/json'},
        method='POST'
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result.get('response', '')
    except urllib.error.URLError as e:
        raise ConnectionError(f"无法连接到Ollama服务: {e}")
    except Exception as e:
        raise RuntimeError(f"生成失败: {e}")


def generate_article(topic: dict, output_dir: Path) -> bool:
    """
    生成单篇文章

    Args:
        topic: 包含filename、title、prompt的字典
        output_dir: 输出目录

    Returns:
        是否成功
    """
    filename = topic["filename"]
    title = topic["title"]
    prompt_text = topic["prompt"]

    output_file = output_dir / f"mock_interview_{filename}.md"

    # 如果文件已存在，跳过
    if output_file.exists():
        print(f"  [SKIP] {title} (已存在)")
        return True

    print(f"\n  [生成] {title}")
    print(f"  提示词长度: {len(prompt_text)} 字符")

    try:
        # 调用模型生成
        start_time = time.time()
        response = generate_with_ollama(prompt_text)
        elapsed_time = time.time() - start_time

        if not response or len(response) < 100:
            print(f"  [ERROR] 生成内容过短或为空")
            return False

        # 构建Markdown内容
        content = f"""# {title}

> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
> 模型: {settings.ollama_model}
> 用途: 面试准备与技术学习

---

{response}

---

*本文档由 NIANAIN 数据合成器自动生成，用于RAG系统测试与训练*
"""

        # 保存文件
        output_file.write_text(content, encoding='utf-8')

        print(f"  [OK] 已保存到: {output_file}")
        print(f"  生成耗时: {elapsed_time:.1f}s | 文章长度: {len(content)} 字符")

        return True

    except Exception as e:
        print(f"  [ERROR] 生成失败: {e}")
        return False


def main():
    """主函数"""
    print("=" * 60)
    print("NIANAIN 数据合成器")
    print("使用 Ollama 生成技术面试文章")
    print("=" * 60)

    # 检查Ollama连接
    print(f"\n[配置检查]")
    print(f"  Ollama地址: {settings.ollama_base_url}")
    print(f"  使用模型: {settings.ollama_model}")

    # 测试连接
    try:
        print(f"\n  测试连接中...")
        test_response = generate_with_ollama("Hello", timeout=60)
        print(f"  [OK] Ollama连接正常")
        print(f"  测试响应: {test_response[:50]}...")
    except Exception as e:
        print(f"  [ERROR] Ollama连接失败: {e}")
        print(f"\n请确保:")
        print(f"  1. Ollama服务已启动 (ollama serve)")
        print(f"  2. 模型 {settings.ollama_model} 已下载")
        print(f"\n下载模型命令: ollama pull {settings.ollama_model}")
        return 1

    # 创建输出目录
    output_dir = Path("data")
    output_dir.mkdir(exist_ok=True)
    print(f"\n[输出目录] {output_dir.absolute()}")

    # 生成文章
    print(f"\n[开始生成] 共 {len(INTERVIEW_TOPICS)} 个主题\n")
    print("注意: 每个主题生成可能需要 30-120 秒，请耐心等待...\n")

    success_count = 0
    fail_count = 0

    for i, topic in enumerate(INTERVIEW_TOPICS, 1):
        print(f"[{i}/{len(INTERVIEW_TOPICS)}]", end="")

        if generate_article(topic, output_dir):
            success_count += 1
        else:
            fail_count += 1

        # 短暂延迟，避免请求过快
        if i < len(INTERVIEW_TOPICS):
            time.sleep(2)

    # 统计结果
    print("\n" + "=" * 60)
    print("生成完成!")
    print("=" * 60)
    print(f"成功: {success_count} | 失败: {fail_count}")
    print(f"\n生成的文件:")

    # 列出生成的文件
    generated_files = sorted(output_dir.glob("mock_interview_*.md"))
    for f in generated_files:
        size_kb = f.stat().st_size / 1024
        print(f"  - {f.name} ({size_kb:.1f} KB)")

    print(f"\n总计: {len(generated_files)} 个文档")

    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
