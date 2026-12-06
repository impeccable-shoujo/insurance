from pymilvus import Function, FunctionType

from core.logging import get_logger
from infra.database import AsyncSessionFactory
from rag.filters import product_filter
from rag.models import ParentChunk
from rag.repository import ParentChunkRepository, RagIngestStateRepository

logger = get_logger(__name__)


def create_reranker(query: str) -> Function:
    return Function(
        name="dashscope_semantic_ranker",
        input_field_names=["text"],
        function_type=FunctionType.RERANK,
        params={
            "reranker": "model",
            "provider": "ali",
            "model_name": "gte-rerank-v2",
            "queries": [query],
            "max_client_batch_size": 5,
        },
    )


class ParentChunkRetriever:
    def __init__(self, vector_store) -> None:
        self.vector_store = vector_store
        logger.info("RAG Retriever 初始化完成")

    async def retrieve(self, query: str, k: int, product_id: int) -> list[ParentChunk]:
        child_chunks = await self.vector_store.asimilarity_search(
            query=query,
            k=k,
            fetch_k=10,
            expr=product_filter(product_id),
            reranker=create_reranker(query),
        )
        parent_ids = list(
            dict.fromkeys(child.metadata["parent_id"] for child in child_chunks)
        )
        if not parent_ids:
            return []

        async with AsyncSessionFactory() as session:
            state = await RagIngestStateRepository(session).get(product_id)
            active_ids = set(state.active_parent_ids) if state else None
            parent_chunks = await ParentChunkRepository(session).list_by_ids(parent_ids)
        if active_ids is not None:
            parent_chunks = [p for p in parent_chunks if str(p.id) in active_ids]
        parent_chunk_map = {str(parent.id): parent for parent in parent_chunks}
        return [
            parent_chunk_map[parent_id]
            for parent_id in parent_ids
            if parent_id in parent_chunk_map
        ]
