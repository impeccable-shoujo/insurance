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

    async def retrieve(
        self, query: str, k: int, product_id: int, section: str | None = None
    ) -> list[ParentChunk]:
        """检索父块。

        `section` 非空时（如"责任免除"）走"超量召回 + 章节后过滤 + 正文兜底"：
        向量召回量放大 4 倍，命中后在父块层按 section_path 子串过滤；
        过滤为空时退回正文 ILIKE 直查，保证"问免责必答免责"。
        过滤放父块层而不是 Milvus expr，因为 section_path 在父块上、
        Milvus 子块 metadata 只有 parent_id，塞进向量库 schema 需要重建集合。
        """
        recall = k * 4 if section else k
        child_chunks = await self.vector_store.asimilarity_search(
            query=query,
            k=recall,
            fetch_k=max(10, recall * 3),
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
            ranked = [
                parent_chunk_map[parent_id]
                for parent_id in parent_ids
                if parent_id in parent_chunk_map
            ]
        if not section:
            return ranked

        filtered = [p for p in ranked if _matches_section(p, section)][:k]
        if filtered:
            return filtered
        return await self._fallback_by_content(product_id, section, k, active_ids)

    async def _fallback_by_content(
        self,
        product_id: int,
        section: str,
        k: int,
        active_ids: set[str] | None,
    ) -> list[ParentChunk]:
        async with AsyncSessionFactory() as session:
            return await ParentChunkRepository(session).search_by_content(
                product_id, section, active_ids, k
            )


def _matches_section(parent: ParentChunk, section: str) -> bool:
    return any(section in str(part) for part in (parent.section_path or []))
