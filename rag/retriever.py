"""
检索模块
包含：Query 预处理（HyDE/子查询拆分）、多路召回、重排序
"""
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from core.config import settings
from database.milvus_client import get_milvus_client

# ==================== 共享 Embedding 模型单例 ====================
_shared_embedding_model = None


def get_shared_embedding_model():
    """获取共享的 BGE-M3 Embedding 模型（单例，避免重复加载 ~2GB）"""
    global _shared_embedding_model
    if _shared_embedding_model is None:
        from sentence_transformers import SentenceTransformer
        print(f"[SharedEmbedding] 加载 BGE-M3 模型: {settings.embedding_model_path}")
        _shared_embedding_model = SentenceTransformer(
            settings.embedding_model_path,
            device=settings.embedding_device
        )
        print("[SharedEmbedding] BGE-M3 模型加载成功")
    return _shared_embedding_model


class EmbeddingProvider:
    """Embedding 提供者：路由到本地 BGE-M3 或远程 embedding API"""

    def __init__(self, model_name: str = None):
        self.model_name = model_name  # None = 本地 BGE-M3

    def embed(self, texts: List[str]) -> np.ndarray:
        """编码文本为向量"""
        if self.model_name:
            from rag.llm_factory import get_llm_factory
            factory = get_llm_factory()
            embeddings = factory.embed_sync(texts, self.model_name)
            return np.array(embeddings)
        else:
            return get_shared_embedding_model().encode(texts, normalize_embeddings=True)

    @property
    def supports_sparse(self) -> bool:
        """本地 BGE-M3 支持稀疏向量，远程 API 不支持"""
        return self.model_name is None


class HyDERewriter:
    """
    HyDE（Hypothetical Document Embedding）Query 改写
    使用 LLM 生成假设性文档，用假设性文档的 embedding 做检索
    """

    def __init__(self, embedding_provider: EmbeddingProvider = None):
        self.embedding_provider = embedding_provider or EmbeddingProvider()

    @property
    def model(self):
        """使用共享的 BGE-M3 模型单例（仅本地模式）"""
        return get_shared_embedding_model()

    def rewrite(self, query: str) -> str:
        """
        HyDE 改写：调用 LLM 生成假设性文档
        如果 LLM 不可用则回退到原 query
        """
        try:
            return self._generate_hypothetical_doc(query)
        except Exception as e:
            print(f"[HyDERewriter] HyDE 生成失败，回退到原 query: {e}")
            return query

    def _generate_hypothetical_doc(self, query: str) -> str:
        """使用 LLM 生成假设性文档（同步调用）"""
        import urllib.request
        import json

        prompt = f"""请针对以下问题，写一段简短的参考文档内容（约200字），这段文档应该能回答这个问题。
注意：直接输出文档内容，不要输出任何其他说明。

问题：{query}"""

        # 优先使用 DashScope（速度快、中文好）
        if settings.dashscope_api_key:
            return self._call_llm_sync(
                base_url=settings.dashscope_base_url,
                api_key=settings.dashscope_api_key,
                model="qwen-turbo",
                prompt=prompt,
            )

        # 备选 DeepSeek
        if settings.deepseek_api_key:
            return self._call_llm_sync(
                base_url=settings.deepseek_base_url,
                api_key=settings.deepseek_api_key,
                model="deepseek-chat",
                prompt=prompt,
            )

        # 无可用 LLM，回退
        return query

    def _call_llm_sync(self, base_url: str, api_key: str, model: str, prompt: str) -> str:
        """同步调用 OpenAI 兼容 API（用于 HyDE）"""
        import urllib.request
        import json

        url = f"{base_url}/chat/completions"
        body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": "你是一个AI技术领域的文档生成助手。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.5,
            "max_tokens": 300,
        }).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
            result = data["choices"][0]["message"]["content"].strip()
            print(f"[HyDERewriter] HyDE 改写完成: {result[:80]}...")
            return result

    def embed(self, texts: List[str]) -> np.ndarray:
        """编码文本为向量"""
        return self.embedding_provider.embed(texts)


class MultiVectorRetriever:
    """
    多路召回检索器
    - 稀疏向量（BM25/关键词）召回
    - 稠密向量（语义）召回
    - 结果合并与排序
    """

    def __init__(
        self,
        collection_name: str = None,
        top_k: int = None,
        sparse_weight: float = None,
        dense_weight: float = None,
        embedding_provider: EmbeddingProvider = None
    ):
        self.collection_name = collection_name or settings.milvus_collection
        self.top_k = top_k or settings.top_k
        self.sparse_weight = sparse_weight or settings.sparse_weight
        self.dense_weight = dense_weight or settings.dense_weight
        self.sparse_threshold = settings.sparse_threshold
        self.milvus_client = get_milvus_client()
        self.embedding_provider = embedding_provider or EmbeddingProvider()
        self.hyde_rewriter = HyDERewriter(embedding_provider=self.embedding_provider)

    @property
    def sparse_model(self):
        """使用共享的 BGE-M3 模型单例"""
        return get_shared_embedding_model()

    def retrieve(
        self,
        query: str,
        use_hyde: bool = True,
        use_rerank: bool = False
    ) -> List[Dict[str, Any]]:
        """执行混合多路召回（稠密 + BGE-M3 稀疏）"""
        print(f"[MultiVectorRetriever] 开始混合检索，query: {query}, use_hyde: {use_hyde}")
        # 1. Query 预处理
        if use_hyde:
            rewritten_query = self.hyde_rewrite(query)
            print(f"[MultiVectorRetriever] HyDE 改写完成: {rewritten_query}")
        else:
            rewritten_query = query

        # 2. 稠密向量召回（BGE-M3 语义检索）
        dense_results = self.dense_retrieve(rewritten_query)
        print(f"[MultiVectorRetriever] 稠密向量召回: {len(dense_results)} 个结果")

        # 3. BGE-M3 稀疏向量召回（关键词权重匹配，92% 阈值）
        sparse_results = self.sparse_retrieve(rewritten_query, dense_results)
        print(f"[MultiVectorRetriever] 稀疏向量召回: {len(sparse_results)} 个结果")

        # 4. 结果合并（加权融合）
        merged_results = self.merge_results(dense_results, sparse_results)
        print(f"[MultiVectorRetriever] 合并结果: {len(merged_results)} 个最终结果")

        return merged_results

    def hyde_rewrite(self, query: str) -> str:
        """HyDE Query 改写"""
        return self.hyde_rewriter.rewrite(query)

    def dense_retrieve(self, query: str) -> List[Dict[str, Any]]:
        """稠密向量召回（BGE-M3 语义匹配）"""
        try:
            query_embedding = self.hyde_rewriter.embed([query])[0]
            print(f"[MultiVectorRetriever] Query embedding 生成成功，维度: {len(query_embedding)}")
        except Exception as e:
            print(f"[MultiVectorRetriever] Embedding 失败: {e}")
            import traceback
            traceback.print_exc()
            return []

        try:
            print(f"[MultiVectorRetriever] 开始 Milvus 搜索，top_k: {self.top_k * 3}")
            results = self.milvus_client.search(
                collection_name=self.collection_name,
                vectors=[query_embedding.tolist()],
                top_k=self.top_k * 3,
                output_fields=["id", "parent_id", "chunk_text", "parent_text", "metadata"]
            )
        except Exception as e:
            print(f"[MultiVectorRetriever] Milvus 搜索失败: {e}")
            import traceback
            traceback.print_exc()
            return []

        parsed_results = []
        if results and results[0]:
            print(f"[MultiVectorRetriever] Milvus 返回 {len(results[0])} 个结果")
            for hit in results[0]:
                metadata = hit.entity.get("metadata", {})
                if isinstance(metadata, str):
                    import json, ast
                    try:
                        metadata = json.loads(metadata)
                    except:
                        try:
                            metadata = ast.literal_eval(metadata)
                        except:
                            metadata = {}
                parsed_results.append({
                    "id": hit.id,
                    "score": hit.distance,
                    "chunk_text": hit.entity.get("chunk_text", ""),
                    "parent_text": hit.entity.get("parent_text", ""),
                    "metadata": metadata,
                    "retrieval_type": "dense"
                })
        else:
            print(f"[MultiVectorRetriever] Milvus 没有返回结果")

        print(f"[MultiVectorRetriever] 稠密检索解析出 {len(parsed_results)} 个文档")
        return parsed_results

    def sparse_retrieve(self, query: str, dense_candidates: List[Dict] = None) -> List[Dict[str, Any]]:
        """
        BGE-M3 稀疏向量召回（词权重匹配）
        批量编码所有候选文档，避免 N+1 模型推理
        远程 embedding API 不支持稀疏向量，自动跳过
        """
        if not self.embedding_provider.supports_sparse:
            return []
        if not dense_candidates:
            return []

        try:
            # 批量编码：query + 所有候选文档一次性推理
            chunks = [doc.get("chunk_text", "") for doc in dense_candidates]
            valid_indices = [i for i, c in enumerate(chunks) if c.strip()]
            if not valid_indices:
                return []

            all_texts = [query] + [chunks[i] for i in valid_indices]
            all_sparse = self.sparse_model.encode(
                all_texts,
                return_dense=False,
                return_sparse=True
            )["sparse_embedding"]

            if not all_sparse or len(all_sparse) < len(all_texts):
                return []

            query_sparse = all_sparse[0]
            doc_sparse_list = all_sparse[1:]

            sparse_results = []
            for idx, doc_sparse in zip(valid_indices, doc_sparse_list):
                if not doc_sparse or len(doc_sparse) == 0:
                    continue
                sparse_score = self._compute_sparse_similarity(query_sparse, doc_sparse)
                if sparse_score >= self.sparse_threshold:
                    sparse_results.append({
                        **dense_candidates[idx],
                        "score": float(sparse_score),
                        "retrieval_type": "sparse"
                    })

            print(f"[MultiVectorRetriever] BGE-M3 稀疏检索: {len(sparse_results)} 个结果 >= {self.sparse_threshold}")
            return sparse_results

        except Exception as e:
            if "return_sparse" not in str(e):
                print(f"[MultiVectorRetriever] BGE-M3 稀疏检索失败: {e}")
            return []

    def _compute_sparse_similarity(self, query_sparse, doc_sparse) -> float:
        """计算两个稀疏向量的余弦相似度"""
        # query_sparse 和 doc_sparse 是 dict-like 对象 {token_id: weight}
        if isinstance(query_sparse, dict):
            q_dict = query_sparse
        else:
            q_dict = {int(k): float(v) for k, v in query_sparse.items()}

        if isinstance(doc_sparse, dict):
            d_dict = doc_sparse
        else:
            d_dict = {int(k): float(v) for k, v in doc_sparse.items()}

        # 计算点积（公共 token 的权重乘积之和）
        dot_product = 0.0
        q_norm_sq = 0.0
        d_norm_sq = 0.0

        for token_id, weight in q_dict.items():
            q_norm_sq += weight * weight
            if token_id in d_dict:
                dot_product += weight * d_dict[token_id]

        for weight in d_dict.values():
            d_norm_sq += weight * weight

        q_norm = np.sqrt(q_norm_sq) if q_norm_sq > 0 else 1.0
        d_norm = np.sqrt(d_norm_sq) if d_norm_sq > 0 else 1.0

        return dot_product / (q_norm * d_norm) if (q_norm * d_norm) > 0 else 0.0

    def merge_results(
        self,
        dense_results: List[Dict],
        sparse_results: List[Dict]
    ) -> List[Dict]:
        """加权融合稠密和稀疏结果"""
        merged = {}

        for r in dense_results:
            key = r.get("id") or r.get("chunk_text", "")[:50]
            if key not in merged:
                merged[key] = r
                merged[key]["score"] = r.get("score", 0) * self.dense_weight

        for r in sparse_results:
            key = r.get("id") or r.get("chunk_text", "")[:50]
            if key in merged:
                merged[key]["score"] += r.get("score", 0) * self.sparse_weight
                merged[key]["retrieval_type"] = "hybrid"
            else:
                merged[key] = r
                merged[key]["score"] = r.get("score", 0) * self.sparse_weight

        sorted_results = sorted(merged.values(), key=lambda x: x.get("score", 0), reverse=True)
        return sorted_results[:self.top_k]


class Reranker:
    """
    重排序器
    优先使用云端 Reranker（如 Qwen），本地模型（BGE-Reranker-Large）作为备选
    """

    def __init__(self, model_path: str = None, use_cloud: bool = True):
        self.model_path = model_path or settings.reranker_model_path
        self.use_cloud = use_cloud
        self._local_model = None
        self._cloud_available = None  # 缓存云端可用性

    @property
    def cloud_available(self):
        """检查云端 Reranker 是否可用（Qwen 等）"""
        if self._cloud_available is not None:
            return self._cloud_available
        
        # 检查是否有 Qwen API Key 可用
        if settings.dashscope_api_key:
            self._cloud_available = True
        elif settings.deepseek_api_key:
            self._cloud_available = True
        else:
            self._cloud_available = False
        return self._cloud_available

    @property
    def local_model(self):
        """懒加载本地 Reranker 模型"""
        if self._local_model is None:
            try:
                from sentence_transformers import CrossEncoder
                print(f"[Reranker] 从本地加载 CrossEncoder 模型: {self.model_path}")
                self._local_model = CrossEncoder(
                    self.model_path,
                    max_length=512,
                    device="cpu"
                )
                print("[Reranker] CrossEncoder 本地模型加载成功")
            except Exception as e:
                print(f"[Reranker] CrossEncoder 加载失败: {e}")
                try:
                    from FlagEmbedding import FlagReranker
                    print(f"[Reranker] 尝试 FlagReranker: {self.model_path}")
                    self._local_model = FlagReranker(self.model_path, use_fp16=False)
                    self._local_model._use_flag = True
                    print("[Reranker] FlagReranker 本地模型加载成功")
                except Exception as e2:
                    print(f"[Reranker] 本地模型加载也失败: {e2}")
                    self._local_model = None
        return self._local_model

    def rerank(
        self,
        query: str,
        results: List[Dict[str, Any]],
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        对结果进行重排序
        优先使用云端（Qwen），失败则回退到本地
        """
        if not results:
            return results

        top_k = top_k or settings.rerank_top_k

        # 尝试云端 Reranker（优先）
        if self.use_cloud and self.cloud_available:
            try:
                cloud_result = self._rerank_cloud(query, results)
                if cloud_result:
                    print("[Reranker] 云端重排序成功")
                    return cloud_result[:top_k]
            except Exception as e:
                print(f"[Reranker] 云端重排序失败，回退本地: {e}")

        # 本地重排序（备选）
        if self.local_model:
            try:
                return self._rerank_local(query, results, top_k)
            except Exception as e:
                print(f"[Reranker] 本地重排序也失败: {e}")

        # 都失败则返回原始结果
        print("[Reranker] 所有重排序方式都不可用，返回原始结果")
        return results[:top_k]

    def _rerank_cloud(self, query: str, results: List[Dict]) -> List[Dict]:
        """
        使用云端 API 进行重排序（优先使用 Qwen）
        这里使用 LLM 作为 reranker 的替代方案
        """
        # 构建候选文档
        docs = [r.get("parent_text", "") or r.get("chunk_text", "") for r in results]
        
        # 使用 Qwen API 进行重排序（通过 prompt 让 LLM 选出最相关的）
        prompt = self._build_rerank_prompt(query, docs)
        
        # 调用 LLM
        reranked_indices = self._call_llm_for_rerank(prompt, len(docs))
        
        if reranked_indices:
            # 根据返回的索引重新排序
            reranked = []
            for idx in reranked_indices:
                if 0 <= idx < len(results):
                    results[idx]["rerank_score"] = 1.0 - (reranked_indices.index(idx) / len(reranked_indices))
                    reranked.append(results[idx])
            # 添加没有被选中的
            used_indices = set(reranked_indices)
            for i, r in enumerate(results):
                if i not in used_indices:
                    r["rerank_score"] = 0.0
                    reranked.append(r)
            return reranked
        return results

    def _build_rerank_prompt(self, query: str, docs: List[str]) -> str:
        """构建 LLM 重排序 Prompt"""
        docs_str = "\n".join([f"[{i+1}] {doc[:200]}..." for i, doc in enumerate(docs)])
        return f"""作为文档检索助手，请根据用户查询，对以下候选文档按相关性从高到低排序，只返回文档编号（逗号分隔），不要其他内容。

用户查询: {query}

候选文档:
{docs_str}

请返回最相关文档的编号（例如: 3,1,5,2,4）:"""

    def _call_llm_for_rerank(self, prompt: str, num_docs: int) -> List[int]:
        """调用 LLM 获取重排序结果"""
        try:
            from rag.llm_factory import get_llm_factory
            factory = get_llm_factory()
            
            # 优先使用 Qwen
            model_name = "qwen-turbo"
            if not factory.has_model(model_name):
                model_name = "deepseek-chat"
            
            response = factory.chat_sync(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=200
            )
            
            # 解析响应（提取数字）
            import re
            numbers = re.findall(r'\d+', response)
            # 转成 0-based
            indices = [int(n) - 1 for n in numbers if 1 <= int(n) <= num_docs]
            # 去重
            seen = set()
            unique_indices = []
            for idx in indices:
                if idx not in seen:
                    seen.add(idx)
                    unique_indices.append(idx)
            return unique_indices
        except Exception as e:
            print(f"[Reranker] LLM 重排序调用失败: {e}")
            return None

    def _rerank_local(self, query: str, results: List[Dict], top_k: int) -> List[Dict]:
        """本地重排序"""
        # 构建 Query-Document 对
        pairs = [[query, r.get("parent_text", "") or r.get("chunk_text", "")] for r in results]

        # 计算重排序分数
        if hasattr(self.local_model, '_use_flag') and self.local_model._use_flag:
            scores = self.local_model.compute_score(pairs)
        else:
            scores = self.local_model.predict(pairs)

        # 注入重排序分数并排序
        import numpy as np
        if isinstance(scores, np.ndarray):
            scores = scores.tolist()
        if not isinstance(scores, (list, tuple)):
            scores = [scores]
        for i, score in enumerate(scores):
            if i < len(results):
                results[i]["rerank_score"] = float(score)

        results = sorted(results, key=lambda x: x.get("rerank_score", 0), reverse=True)
        return results[:top_k]


class RAGRetriever:
    """RAG 检索入口 - 混合检索 + 双路召回 + 去重 + 重排"""

    def __init__(
        self,
        collection_name: str = None,
        top_k: int = None,
        use_hyde: bool = True,
        use_rerank: bool = True,
        embedding_model: str = None,
        retrieval_mode: str = "hybrid"  # "hybrid" | "dense" | "sparse"
    ):
        embedding_provider = EmbeddingProvider(model_name=embedding_model)
        self.retriever = MultiVectorRetriever(
            collection_name=collection_name,
            top_k=top_k,
            embedding_provider=embedding_provider
        )
        self.reranker = Reranker()
        self.use_hyde = use_hyde
        self.use_rerank = use_rerank
        self.retrieval_mode = retrieval_mode  # 新增：检索模式

    def retrieve(self, query: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        完整检索流程：
        1. Query 预处理（HyDE）
        2. 多路召回（根据模式：混合/稠密/稀疏）
        3. 按父块去重
        4. 重排序
        5. Top-K 选择
        """
        print(f"[RAGRetriever] ============== 开始检索流程 ==============")
        print(f"[RAGRetriever] Query: {query}")
        print(f"[RAGRetriever] 检索模式: {self.retrieval_mode}")

        # 1. Query 预处理（HyDE 改写）
        if self.use_hyde:
            rewritten_query = self.retriever.hyde_rewrite(query)
            print(f"[RAGRetriever] HyDE 改写: {rewritten_query}")
        else:
            rewritten_query = query

        # 2. 根据模式执行召回
        results = []
        if self.retrieval_mode == "hybrid":
            # 混合召回（稠密 + 稀疏）
            results = self.retriever.retrieve(query=rewritten_query, use_hyde=False)
        elif self.retrieval_mode == "dense":
            # 仅稠密向量召回
            results = self.retriever.dense_retrieve(rewritten_query)
        elif self.retrieval_mode == "sparse":
            # 仅稀疏向量（关键词）召回
            dense_candidates = self.retriever.dense_retrieve(rewritten_query)
            results = self.retriever.sparse_retrieve(rewritten_query, dense_candidates)
        
        print(f"[RAGRetriever] 第1步召回: {len(results)} 个结果")

        # 3. 按父块去重（同一个父块只保留分数最高的子块）
        if results:
            results = self._deduplicate_by_parent(results)
            print(f"[RAGRetriever] 第2步去重: {len(results)} 个结果")

        # 4. 重排序（精排）
        if self.use_rerank and results:
            results = self.reranker.rerank(query, results)
            print(f"[RAGRetriever] 第3步重排: {len(results)} 个结果")

        # 5. 最终 Top-K
        final_results = results[:self.retriever.top_k]
        print(f"[RAGRetriever] 第4步最终: {len(final_results)} 个结果")
        print(f"[RAGRetriever] ============== 检索完成 ==============")
        
        return rewritten_query, final_results

    def _deduplicate_by_parent(self, results: List[Dict]) -> List[Dict]:
        """
        按父块去重：
        - 同一个文档的多个子块命中，只保留分数最高的
        - 使用 parent_id 或 parent_text 的前100字符作为 key
        """
        parent_map = {}
        
        for result in results:
            # 确定去重用的 key
            parent_id = result.get("parent_id")
            if parent_id is not None:
                key = f"pid_{parent_id}"
            else:
                parent_text = result.get("parent_text", "")
                key = f"ptxt_{parent_text[:100]}"
            
            # 只保留分数最高的
            if key not in parent_map or result.get("score", 0) > parent_map[key].get("score", 0):
                parent_map[key] = result
        
        # 转回列表并保持原排序
        deduped = list(parent_map.values())
        deduped.sort(key=lambda x: x.get("score", 0), reverse=True)
        return deduped