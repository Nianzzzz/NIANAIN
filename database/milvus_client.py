"""
Milvus 向量数据库连接客户端
单例模式确保全局只有一个连接
"""
from typing import Optional, List, Dict, Any
from pymilvus import connections, Collection, FieldSchema, CollectionSchema, DataType, utility
from core.config import settings


class MilvusClient:
    """Milvus 向量数据库客户端（单例）"""

    _instance: Optional["MilvusClient"] = None
    _collection: Optional[Collection] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化连接"""
        if not hasattr(self, "_initialized"):
            self._connect()
            self._initialized = True

    def _connect(self) -> None:
        """建立 Milvus 连接"""
        alias = "default"
        if settings.milvus_user and settings.milvus_password:
            connections.connect(
                alias=alias,
                host=settings.milvus_host,
                port=settings.milvus_port,
                user=settings.milvus_user,
                password=settings.milvus_password
            )
        else:
            connections.connect(
                alias=alias,
                host=settings.milvus_host,
                port=settings.milvus_port
            )
        print(f"[Milvus] 连接到 {settings.milvus_host}:{settings.milvus_port}")

    def get_collection(self, name: str = None) -> Collection:
        """获取 Collection 实例"""
        collection_name = name or settings.milvus_collection
        if self._collection is None or self._collection.name != collection_name:
            self._collection = Collection(collection_name)
        return self._collection

    def create_collection_if_not_exists(
        self,
        collection_name: str,
        dimension: int = 1024,
        description: str = ""
    ) -> Collection:
        """
        创建 Collection（如果不存在）
        使用父子块结构：parent_id 用于溯源，child_vector 用于检索
        """
        if utility.has_collection(collection_name):
            # 检查维度是否匹配
            try:
                col = Collection(collection_name)
                for field in col.schema.fields:
                    if field.name == "child_vector":
                        params = getattr(field, 'params', {}) or {}
                        existing_dim = params.get('dim', 0)
                        if existing_dim and existing_dim != dimension:
                            print(f"[Milvus] 维度不匹配 (现有={existing_dim}, 新={dimension}), 重建 Collection")
                            col.drop()
                            break
                        else:
                            return self.get_collection(collection_name)
            except Exception:
                return self.get_collection(collection_name)

        # 定义 schema
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(name="parent_id", dtype=DataType.INT64, description="父块 ID"),
            FieldSchema(name="doc_id", dtype=DataType.INT64, description="文档 ID"),
            FieldSchema(name="chunk_text", dtype=DataType.VARCHAR, max_length=65535, description="子块文本"),
            FieldSchema(name="parent_text", dtype=DataType.VARCHAR, max_length=65535, description="父块文本"),
            FieldSchema(name="metadata", dtype=DataType.VARCHAR, max_length=4096, description="元数据 JSON"),
            FieldSchema(name="child_vector", dtype=DataType.FLOAT_VECTOR, dim=dimension, description="子块向量"),
        ]

        schema = CollectionSchema(fields=fields, description=description)
        collection = Collection(name=collection_name, schema=schema)

        # 创建索引
        index_params = {
            "metric_type": "COSINE",
            "index_type": "AUTOINDEX"
        }
        collection.create_index(field_name="child_vector", index_params=index_params)

        print(f"[Milvus] 创建 Collection: {collection_name}")
        return collection

    def insert(
        self,
        collection_name: str,
        data: List[Dict[str, Any]]
    ) -> List[int]:
        """插入向量数据"""
        collection = self.get_collection(collection_name)
        result = collection.insert(data)
        collection.flush()
        return result.primary_keys

    def search(
        self,
        collection_name: str,
        vectors: List[List[float]],
        top_k: int = 5,
        output_fields: List[str] = None
    ) -> List[Any]:
        """向量搜索"""
        collection = self.get_collection(collection_name)
        collection.load()
        
        # 先检查 collection 的总数
        total_count = collection.num_entities
        print(f"[Milvus] 搜索 {collection_name}，当前有 {total_count} 个实体")

        search_params = {"metric_type": "COSINE", "params": {}}
        if output_fields is None:
            output_fields = ["id", "parent_id", "chunk_text", "parent_text", "metadata"]

        results = collection.search(
            data=vectors,
            anns_field="child_vector",
            param=search_params,
            limit=top_k,
            output_fields=output_fields
        )
        
        print(f"[Milvus] 搜索返回结果: {len(results)} 批，每批结果数: {[len(r) for r in results] if results else 0}")
        return results

    def query(
        self,
        collection_name: str,
        filter_expr: str,
        output_fields: List[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """条件查询"""
        collection = self.get_collection(collection_name)
        collection.load()

        if output_fields is None:
            output_fields = ["id", "parent_id", "chunk_text", "parent_text", "metadata"]

        results = collection.query(
            expr=filter_expr,
            output_fields=output_fields,
            limit=limit
        )
        return results

    def delete_by_doc_id(self, collection_name: str, doc_id: int) -> int:
        """删除指定 doc_id 的所有向量"""
        collection = self.get_collection(collection_name)
        collection.load()
        results = collection.query(
            expr=f'doc_id == {doc_id}',
            output_fields=["id"],
            limit=10000
        )
        if results:
            ids = [r["id"] for r in results]
            collection.delete(f"id in {ids}")
            collection.flush()
            return len(ids)
        return 0

    def close(self) -> None:
        """关闭连接"""
        connections.disconnect("default")


def get_milvus_client() -> MilvusClient:
    """获取 Milvus 客户端单例"""
    return MilvusClient()