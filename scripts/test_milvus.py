#!/usr/bin/env python3
"""检查 Milvus 中的数据"""
import sys
from pathlib import Path

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).parent))

from core.config import settings
from database.milvus_client import get_milvus_client

def main():
    print("=" * 60)
    print("检查 Milvus 数据")
    print("=" * 60)
    
    milvus = get_milvus_client()
    collection_name = settings.milvus_collection
    
    print(f"\nCollection 名称: {collection_name}")
    
    try:
        collection = milvus.get_collection(collection_name)
        total_count = collection.num_entities
        print(f"\n当前实体数量: {total_count}")
        
        if total_count > 0:
            # 查询全部数据（限制 10 条）
            print("\n查询前 10 条数据:")
            results = milvus.query(
                collection_name=collection_name,
                filter_expr="id > 0",
                output_fields=["id", "doc_id", "chunk_text", "parent_id", "metadata"],
                limit=10
            )
            
            print(f"\n找到 {len(results)} 条结果:")
            for i, r in enumerate(results):
                print(f"\n--- 第 {i+1} 条 ---")
                print(f"id: {r['id']}")
                print(f"doc_id: {r['doc_id']}")
                print(f"parent_id: {r['parent_id']}")
                print(f"chunk_text: {r['chunk_text'][:100]}...")
                print(f"metadata: {r['metadata']}")
        else:
            print("\nMilvus 中没有数据！")
            
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
        
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
