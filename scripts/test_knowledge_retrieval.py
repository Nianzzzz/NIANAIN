"""
知识检索功能测试脚本
测试模型分类、embedding 模型选择、检索器初始化等功能
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag.llm_factory import (
    _categorize_model,
    get_available_models,
    LLMFactory,
    _user_provider_configs,
    _config_lock,
    PROVIDER_CATALOG,
    get_embedding_dimension,
)


def test_categorize_model():
    """测试模型分类功能"""
    print("=" * 60)
    print("测试 1: 模型分类功能")
    print("=" * 60)
    
    test_cases = [
        # (model_name, expected_type)
        ("nvidia/nv-embedqa-e5-v5", "embedding"),
        ("nvidia/nv-embedqa-mistral-7b-v2", "embedding"),
        ("nvidia/nv-embed-v1", "embedding"),
        ("nvidia/embed-qa-4", "embedding"),
        ("BAAI/bge-m3", "embedding"),
        ("BAAI/bge-large-zh-v1.5", "embedding"),
        ("text-embedding-v3", "embedding"),
        ("text-embedding-3-small", "embedding"),
        ("qwen-max", "chat"),
        ("deepseek-chat", "chat"),
        ("qwen/qwen3.5-122b-a10b", "chat"),
        ("deepseek-ai/deepseek-v4-flash", "chat"),
        ("BAAI/bge-reranker-v2-m3", "rerank"),
        ("qwen-vl-max", "vl"),
    ]
    
    passed = 0
    failed = 0
    
    for model_name, expected_type in test_cases:
        actual_type = _categorize_model(model_name)
        status = "PASS" if actual_type == expected_type else "FAIL"
        if status == "PASS":
            passed += 1
        else:
            failed += 1
        print(f"  [{status}] {model_name} -> {actual_type} (期望: {expected_type})")
    
    print(f"\n结果: {passed} 通过, {failed} 失败")
    return failed == 0


def test_get_embedding_dimension():
    """测试 embedding 维度获取"""
    print("\n" + "=" * 60)
    print("测试 2: Embedding 维度获取")
    print("=" * 60)
    
    test_cases = [
        ("nvidia/nv-embedqa-e5-v5", 1024),
        ("nvidia/nv-embedqa-mistral-7b-v2", 1024),
        ("BAAI/bge-m3", 1024),
        ("text-embedding-v3", 1024),
        ("text-embedding-3-small", 1536),
        ("text-embedding-3-large", 3072),
    ]
    
    passed = 0
    failed = 0
    
    for model_name, expected_dim in test_cases:
        actual_dim = get_embedding_dimension(model_name)
        status = "PASS" if actual_dim == expected_dim else "FAIL"
        if status == "PASS":
            passed += 1
        else:
            failed += 1
        print(f"  [{status}] {model_name} -> {actual_dim} (期望: {expected_dim})")
    
    print(f"\n结果: {passed} 通过, {failed} 失败")
    return failed == 0


def test_get_available_models():
    """测试获取可用模型列表"""
    print("\n" + "=" * 60)
    print("测试 3: 获取可用模型列表")
    print("=" * 60)
    
    # 模拟用户配置
    with _config_lock:
        _user_provider_configs.clear()
        _user_provider_configs["nvidia"] = {
            "api_key": "test-key",
            "base_url": "https://integrate.api.nvidia.com/v1",
            "models": [
                "nvidia/nv-embedqa-e5-v5",
                "nvidia/nv-embedqa-mistral-7b-v2",
                "nvidia/llama-3.1-nemotron-70b-instruct",
                "deepseek-ai/deepseek-v4-flash",
            ],
        }
        _user_provider_configs["dashscope"] = {
            "api_key": "test-key",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "models": [
                "qwen-max",
                "qwen-turbo",
                "text-embedding-v3",
            ],
        }
    
    # 测试获取所有模型
    print("\n获取所有模型:")
    all_models = get_available_models()
    for provider, models in all_models.items():
        print(f"  {provider}: {len(models)} 个模型")
        for m in models[:3]:
            print(f"    - {m}")
        if len(models) > 3:
            print(f"    ... 还有 {len(models) - 3} 个")
    
    # 测试获取 embedding 模型
    print("\n获取 embedding 模型:")
    embedding_models = get_available_models("embedding")
    for provider, models in embedding_models.items():
        print(f"  {provider}: {models}")
    
    # 测试获取 chat 模型
    print("\n获取 chat 模型:")
    chat_models = get_available_models("chat")
    for provider, models in chat_models.items():
        print(f"  {provider}: {models}")
    
    # 验证 NVIDIA embedding 模型是否正确分类
    nvidia_models = all_models.get("NVIDIA NIM", [])
    nvidia_embedding = [m for m in nvidia_models if _categorize_model(m) == "embedding"]
    nvidia_chat = [m for m in nvidia_models if _categorize_model(m) == "chat"]
    
    print(f"\nNVIDIA 模型分类验证:")
    print(f"  Embedding 模型: {nvidia_embedding}")
    print(f"  Chat 模型: {nvidia_chat}")
    
    passed = len(nvidia_embedding) == 2 and len(nvidia_chat) == 2
    print(f"\n结果: {'PASS' if passed else 'FAIL'}")
    return passed


def test_resolve_provider():
    """测试厂商解析功能"""
    print("\n" + "=" * 60)
    print("测试 4: 厂商解析功能")
    print("=" * 60)
    
    factory = LLMFactory()
    
    test_cases = [
        ("nvidia/nv-embedqa-e5-v5", "nvidia"),
        ("nvidia/llama-3.1-nemotron-70b-instruct", "nvidia"),
        ("deepseek-ai/deepseek-v4-flash", "nvidia"),
        ("qwen-max", "dashscope"),
        ("text-embedding-v3", "dashscope"),
    ]
    
    passed = 0
    failed = 0
    
    for model_name, expected_provider in test_cases:
        actual_provider = factory._resolve_provider(model_name)
        status = "PASS" if actual_provider == expected_provider else "FAIL"
        if status == "PASS":
            passed += 1
        else:
            failed += 1
        print(f"  [{status}] {model_name} -> {actual_provider} (期望: {expected_provider})")
    
    print(f"\n结果: {passed} 通过, {failed} 失败")
    return failed == 0


def test_is_nvidia_model():
    """测试 NVIDIA 模型识别"""
    print("\n" + "=" * 60)
    print("测试 5: NVIDIA 模型识别")
    print("=" * 60)
    
    test_cases = [
        ("nvidia/nv-embedqa-e5-v5", True),
        ("nvidia/llama-3.1-nemotron-70b-instruct", True),
        ("deepseek-ai/deepseek-v4-flash", True),
        ("qwen/qwen3.5-122b-a10b", True),
        ("qwen-max", False),
        ("deepseek-chat", False),
        ("gpt-4", False),
    ]
    
    passed = 0
    failed = 0
    
    for model_name, expected in test_cases:
        actual = LLMFactory.is_nvidia_model(model_name)
        status = "PASS" if actual == expected else "FAIL"
        if status == "PASS":
            passed += 1
        else:
            failed += 1
        print(f"  [{status}] {model_name} -> {actual} (期望: {expected})")
    
    print(f"\n结果: {passed} 通过, {failed} 失败")
    return failed == 0


def main():
    print("知识检索功能测试")
    print("=" * 60)
    
    results = []
    
    results.append(("模型分类功能", test_categorize_model()))
    results.append(("Embedding 维度获取", test_get_embedding_dimension()))
    results.append(("获取可用模型列表", test_get_available_models()))
    results.append(("厂商解析功能", test_resolve_provider()))
    results.append(("NVIDIA 模型识别", test_is_nvidia_model()))
    
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"  [{status}] {name}")
    
    all_passed = all(r[1] for r in results)
    print(f"\n总体结果: {'全部通过' if all_passed else '部分失败'}")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
