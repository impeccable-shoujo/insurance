import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from core.logging import get_logger
from infra.database import AsyncSessionFactory, close_db
from modules.product.repository import ProductRepository
from rag import close_rag, get_vector_store
from rag.pipeline import RAGPipeline

logger = get_logger(__name__)


async def find_all_products():
    async with AsyncSessionFactory() as session:
        repository = ProductRepository(session)
        return await repository.find_by_category()


async def main() -> None:
    # 向量库连接参数统一由 rag.get_vector_store 从 settings 读取，
    # 不要在脚本里再硬编码一份（历史上因此出现过「服务连 A、入库连 B」）。
    pipeline = RAGPipeline(get_vector_store())
    try:
        products = await find_all_products()
        logger.info("开始构建RAG知识库", product_count=len(products))
        for index, product in enumerate(products, start=1):
            logger.info(
                "开始处理保险产品",
                progress=f"{index}/{len(products)}",
                product_id=product.id,
                product_name=product.name,
            )
            await pipeline.ingest(product)
        logger.info("RAG知识库构建完成", product_count=len(products))
    finally:
        pipeline.close()
        close_rag()
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())