"""
测试 NVIDIA DeepSeek 模型（原生 OpenAI 格式）
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

import openai
import asyncio

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")
MODELS = ["deepseek-ai/deepseek-v4-flash", "deepseek-ai/deepseek-v4-pro"]

print(f"API Key: {NVIDIA_API_KEY[:20]}..." if NVIDIA_API_KEY else "API Key: NOT FOUND")
print(f"Base URL: {NVIDIA_BASE_URL}")
print()

async def test_non_stream(model: str):
    """测试非流式调用"""
    print(f"[非流式] 测试 {model} ...")
    client = openai.AsyncOpenAI(
        base_url=NVIDIA_BASE_URL,
        api_key=NVIDIA_API_KEY,
        timeout=120.0,
    )
    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant."},
                    {"role": "user", "content": "用一句话介绍什么是RAG"}
                ],
                temperature=1.0,
                top_p=0.95,
                max_tokens=1024,
                extra_body={"chat_template_kwargs": {"thinking": False, "reasoning_effort": "high"}},
            ),
            timeout=120.0
        )
        content = response.choices[0].message.content or ""
        print(f"  -> 响应: {content[:200]}...")
        print(f"  -> tokens: {response.usage.total_tokens if response.usage else 'N/A'}")
        print(f"  -> PASS")
        return True
    except asyncio.TimeoutError:
        print(f"  -> FAIL: 超时")
        return False
    except Exception as e:
        print(f"  -> FAIL: {type(e).__name__}: {e}")
        return False

async def test_stream(model: str):
    """测试流式调用"""
    print(f"[流式] 测试 {model} ...")
    client = openai.AsyncOpenAI(
        base_url=NVIDIA_BASE_URL,
        api_key=NVIDIA_API_KEY,
        timeout=120.0,
    )
    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "用一句话介绍什么是RAG"}
            ],
            temperature=1.0,
            top_p=0.95,
            max_tokens=1024,
            extra_body={"chat_template_kwargs": {"thinking": False, "reasoning_effort": "high"}},
            stream=True,
        )

        content_chars = 0
        reasoning_chars = 0
        async for chunk in stream:
            if not getattr(chunk, "choices", None):
                continue
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta:
                reasoning = getattr(delta, "reasoning", None) or getattr(delta, "reasoning_content", None)
                if reasoning:
                    reasoning_chars += len(reasoning)
                if delta.content:
                    content_chars += len(delta.content)

        print(f"  -> 内容字符: {content_chars}, 推理字符: {reasoning_chars}")
        print(f"  -> PASS")
        return True
    except asyncio.TimeoutError:
        print(f"  -> FAIL: 超时")
        return False
    except Exception as e:
        print(f"  -> FAIL: {type(e).__name__}: {e}")
        return False

async def main():
    for model in MODELS:
        await test_non_stream(model)
        print()
        await test_stream(model)
        print("---")

if __name__ == "__main__":
    asyncio.run(main())
