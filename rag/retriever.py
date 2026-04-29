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
        sparse_weight: float = 0.3,
        dense_weight: float = 0.7
    ):
        self.collection_name = collection_name or settings.milvus_collection
        self.top_k = top_k or settings.top_k
        self.sparse_weight = sparse_weight
        self.dense_weight = dense_weight
        self.milvus_client = get_milvus_client()
        self.hyde_rewriter = HyDERewriter()

    def retrieve(
        self,
        query: str,
        use_hyde: bool = True,
        use_rerank: bool = True
    ) -> List[Dict[str, Any]]:
        """执行多路召回"""
        # 1. Query 预处理
        if use_hyde:
            rewritten_query = self.hyde_rewrite(query)
        else:
            rewritten_query = query

        # 2. 稠密向量召回
        dense_results = self.dense_retrieve(rewritten_query)

        # 3. 稀疏向量召回（BM25）
        sparse_results = self.sparse_retrieve(rewritten_query)

        # 4. 结果合并
        merged_results = self.merge_results(dense_results, sparse_results)

        # 5. 重排序（可选）
        if use_rerank:
            merged_results = self.rerank(query, merged_results)

        return merged_results

    def hyde_rewrite(self, query: str) -> str:
        """HyDE Query 改写"""
        return self.hyde_rewriter.rewrite(query)

    def dense_retrieve(self, query: str) -> List[Dict[str, Any]]:
        """稠密向量召回（语义匹配）"""
        # 编码 query
        query_embedding = self.hyde_rewriter.embed([query])[0]

        # Milvus 向量搜索
        results = self.milvus_client.search(
            collection_name=self.collection_name,
            vectors=[query_embedding.tolist()],
            top_k=self.top_k * 2,  # 多召回一些，后续合并
            output_fields=["id", "parent_id", "chunk_text", "parent_text", "metadata"]
        )

        parsed_results = []
        if results and results[0]:
            for hit in results[0]:
                parsed_results.append({
                    "id": hit.id,
                    "score": hit.distance,
                    "chunk_text": hit.entity.get("chunk_text", ""),
                    "parent_text": hit.entity.get("parent_text", ""),
                    "metadata": hit.entity.get("metadata", {}),
                    "retrieval_type": "dense"
                })

        return parsed_results

    def sparse_retrieve(self, query: str) -> List[Dict[str, Any]]:
        """
        稀疏向量召回（关键词匹配）
        预留 BM25 接口
        """
        # 预留接口：可使用 rank_bm25 或 Elasticsearch
        # 这里简单返回空列表，实际应接入 BM25
        return []

    def merge_results(
        self,
        dense_results: List[Dict],
        sparse_results: List[Dict]
    ) -> List[Dict]:
        """合并稠密和稀疏结果"""
        # 使用字典去重，按分数排序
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
            else:
                merged[key] = r
                merged[key]["score"] = r.get("score", 0) * self.sparse_weight
                merged[key]["retrieval_type"] = "sparse"

        # 排序返回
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