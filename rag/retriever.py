"""
检索模块
包含：Query 预处理（HyDE/子查询拆分）、多路召回、重排序
"""
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from core.config import settings
from database.milvus_client import get_milvus_client


class HyDERewriter:
    """
    HyDE（Hypothetical Document Embedding）Query 改写
    使用假设性文档嵌入提升检索效果
    """

    def __init__(self, model_path: str = None):
        self.model_path = model_path or settings.embedding_model_path
        self._model = None

    @property
    def model(self):
        """懒加载 BGE-M3 模型"""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                print(f"[HyDERewriter] 从本地加载 Embedding 模型: {self.model_path}")

                # 直接使用本地绝对路径
                self._model = SentenceTransformer(
                    self.model_path,
                    device=settings.embedding_device
                )
                print("[HyDERewriter] BGE-M3 模型加载成功")
            except Exception as e:
                print(f"[HyDERewriter] 模型加载失败: {e}")
                raise

        return self._model

    def rewrite(self, query: str) -> str:
        """
        生成假设性回答（待后续实现）
        实际使用时调用 LLM 生成假设性文档，再用原 query 检索
        """
        # 预留接口：调用 LLM 生成假设性回答
        # 假设性文档与原 query 一起编码检索
        # 这里返回原 query，实际应返回 LLM 生成的回答
        return query

    def embed(self, texts: List[str]) -> np.ndarray:
        """编码文本为向量"""
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings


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
        dense_weight: float = None
    ):
        self.collection_name = collection_name or settings.milvus_collection
        self.top_k = top_k or settings.top_k
        self.sparse_weight = sparse_weight or settings.sparse_weight
        self.dense_weight = dense_weight or settings.dense_weight
        self.sparse_threshold = settings.sparse_threshold
        self.milvus_client = get_milvus_client()
        self.hyde_rewriter = HyDERewriter()
        self._sparse_model = None

    @property
    def sparse_model(self):
        """懒加载 BGE-M3 稀疏模型"""
        if self._sparse_model is None:
            try:
                from sentence_transformers import SentenceTransformer
                print(f"[MultiVectorRetriever] 加载 BGE-M3 稀疏模型: {settings.embedding_model_path}")
                self._sparse_model = SentenceTransformer(
                    settings.embedding_model_path,
                    device=settings.embedding_device
                )
                print("[MultiVectorRetriever] BGE-M3 稀疏模型加载成功")
            except Exception as e:
                print(f"[MultiVectorRetriever] 稀疏模型加载失败: {e}")
        return self._sparse_model

    def retrieve(
        self,
        query: str,
        use_hyde: bool = True,
        use_rerank: bool = True
    ) -> List[Dict[str, Any]]:
        """执行混合多路召回（稠密 + BGE-M3 稀疏）"""
        # 1. Query 预处理
        if use_hyde:
            rewritten_query = self.hyde_rewrite(query)
        else:
            rewritten_query = query

        # 2. 稠密向量召回（BGE-M3 语义检索）
        dense_results = self.dense_retrieve(rewritten_query)

        # 3. BGE-M3 稀疏向量召回（关键词权重匹配，92% 阈值）
        sparse_results = self.sparse_retrieve(rewritten_query, dense_results)

        # 4. 结果合并（加权融合）
        merged_results = self.merge_results(dense_results, sparse_results)

        # 5. 重排序（可选）
        if use_rerank:
            merged_results = self.rerank(query, merged_results)

        return merged_results

    def hyde_rewrite(self, query: str) -> str:
        """HyDE Query 改写"""
        return self.hyde_rewriter.rewrite(query)

    def dense_retrieve(self, query: str) -> List[Dict[str, Any]]:
        """稠密向量召回（BGE-M3 语义匹配）"""
        query_embedding = self.hyde_rewriter.embed([query])[0]

        results = self.milvus_client.search(
            collection_name=self.collection_name,
            vectors=[query_embedding.tolist()],
            top_k=self.top_k * 3,
            output_fields=["id", "parent_id", "chunk_text", "parent_text", "metadata"]
        )

        parsed_results = []
        if results and results[0]:
            for hit in results[0]:
                metadata = hit.entity.get("metadata", {})
                if isinstance(metadata, str):
                    import json
                    try: metadata = json.loads(metadata)
                    except: metadata = {}
                parsed_results.append({
                    "id": hit.id,
                    "score": hit.distance,
                    "chunk_text": hit.entity.get("chunk_text", ""),
                    "parent_text": hit.entity.get("parent_text", ""),
                    "metadata": metadata,
                    "retrieval_type": "dense"
                })

        return parsed_results

    def sparse_retrieve(self, query: str, dense_candidates: List[Dict] = None) -> List[Dict[str, Any]]:
        """
        BGE-M3 稀疏向量召回（词权重匹配）
        子块关键词检索 → 命中后返回父块内容

        对稠密候选结果计算稀疏相似度，阈值 >= 92% 的视为命中
        """
        if not self.sparse_model or not dense_candidates:
            return []

        try:
            # BGE-M3 对 query 生成稀疏词权重
            query_sparse = self.sparse_model.encode(
                [query],
                return_dense=False,
                return_sparse=True
            )["sparse_embedding"]
            if not query_sparse or len(query_sparse) == 0:
                return []

            # 对每个稠密候选的 chunk_text 计算稀疏得分
            sparse_results = []
            for doc in dense_candidates:
                chunk = doc.get("chunk_text", "")
                if not chunk.strip():
                    continue

                # 获取文档的稀疏词权重
                doc_sparse = self.sparse_model.encode(
                    [chunk],
                    return_dense=False,
                    return_sparse=True
                )["sparse_embedding"]
                if not doc_sparse or len(doc_sparse) == 0:
                    continue

                # 计算 query 与 chunk 的稀疏相似度（cosine / dot product）
                sparse_score = self._compute_sparse_similarity(query_sparse, doc_sparse)

                # 92% 阈值过滤
                if sparse_score >= self.sparse_threshold:
                    sparse_results.append({
                        **doc,
                        "score": float(sparse_score),
                        "retrieval_type": "sparse"
                    })

            print(f"[MultiVectorRetriever] BGE-M3 稀疏检索: {len(sparse_results)} 个结果 >= {self.sparse_threshold}")
            return sparse_results

        except Exception as e:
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
    使用 BGE-Reranker-Large 对召回结果进行精排
    """

    def __init__(self, model_path: str = None):
        self.model_path = model_path or settings.reranker_model_path
        self._model = None

    @property
    def model(self):
        """懒加载 BGE-Reranker 模型"""
        if self._model is None:
            try:
                from flagembedding import FlagReranker
                print(f"[Reranker] 从本地加载 Reranker 模型: {self.model_path}")

                # 直接使用本地绝对路径
                self._model = FlagReranker(
                    self.model_path,
                    use_fp16=True
                )
                print("[Reranker] BGE-Reranker 模型加载成功")
            except Exception as e:
                print(f"[Reranker] 模型加载失败: {e}")
                self._model = None

        return self._model

    def rerank(
        self,
        query: str,
        results: List[Dict[str, Any]],
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        对结果进行重排序
        使用 BGE-Reranker 进行精排
        """
        if not results:
            return results

        top_k = top_k or settings.rerank_top_k

        # 检查模型是否可用
        if self.model is None:
            print("[Reranker] 模型未加载，返回原始结果")
            return results[:top_k]

        try:
            # 构建 Query-Document 对
            pairs = [[query, r.get("chunk_text", "") or r.get("parent_text", "")] for r in results]

            # 计算重排序分数
            scores = self.model.compute_score(pairs)

            # 注入重排序分数并按分数降序排序
            for i, score in enumerate(scores):
                results[i]["rerank_score"] = score

            # 按重排序分数排序
            results = sorted(results, key=lambda x: x.get("rerank_score", 0), reverse=True)

            return results[:top_k]

        except Exception as e:
            print(f"[Reranker] 重排序失败: {e}")
            return results[:top_k]


class RAGRetriever:
    """RAG 检索入口"""

    def __init__(
        self,
        collection_name: str = None,
        top_k: int = None,
        use_hyde: bool = True,
        use_rerank: bool = True
    ):
        self.retriever = MultiVectorRetriever(
            collection_name=collection_name,
            top_k=top_k
        )
        self.reranker = Reranker()
        self.use_hyde = use_hyde
        self.use_rerank = use_rerank

    def retrieve(self, query: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        检索入口
        返回：改写后的问题 + 排序后的文档列表
        """
        # 多路召回
        results = self.retriever.retrieve(
            query=query,
            use_hyde=self.use_hyde,
            use_rerank=False  # rerank 在下面单独处理
        )

        # 重排序
        if self.use_rerank and results:
            results = self.reranker.rerank(query, results)

        rewritten_query = query  # 实际使用时应返回改写后的 query
        return rewritten_query, results