import asyncio
import sys
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from infra.database import close_db
from rag.pipeline import RAGPipeline
from scripts.ingest_rag import create_vector_store, find_all_products

PRODUCT_IDS = (8, 9, 11)


async def main() -> None:
    vector_store = create_vector_store()
    pipeline = RAGPipeline(vector_store)
    products = await find_all_products()
    try:
        for product_id in PRODUCT_IDS:
            product = next(p for p in products if p.id == product_id)
            print(f"处理产品 {product_id}: {product.name}", flush=True)
            try:
                await pipeline.ingest(product)
                print(f"  成功: 产品 {product_id}", flush=True)
            except Exception as exc:
                print(f"  失败: 产品 {product_id} - {type(exc).__name__}: {str(exc)[:200]}", flush=True)
                traceback.print_exc()
    finally:
        pipeline.close()
        vector_store.client.close()
        await close_db()


asyncio.run(main())
