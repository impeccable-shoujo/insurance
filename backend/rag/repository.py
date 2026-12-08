from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rag.models import ParentChunk, RagIngestState


class ParentChunkRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def delete_by_product_id(self, product_id: int) -> None:
        await self.session.execute(
            delete(ParentChunk).where(ParentChunk.product_id == product_id)
        )

    def add_all(self, parent_chunks: list[ParentChunk]) -> None:
        self.session.add_all(parent_chunks)

    async def list_ids_by_product(self, product_id: int) -> list[str]:
        result = await self.session.scalars(
            select(ParentChunk.id).where(ParentChunk.product_id == product_id)
        )
        return [str(chunk_id) for chunk_id in result]

    async def delete_by_ids(self, ids: Sequence[str]) -> None:
        if not ids:
            return
        await self.session.execute(
            delete(ParentChunk).where(ParentChunk.id.in_([UUID(value) for value in ids]))
        )

    async def list_by_ids(self, ids: Sequence[str]) -> list[ParentChunk]:
        result = await self.session.scalars(
            select(ParentChunk).where(ParentChunk.id.in_(ids))
        )
        return result.all()

    async def search_by_content(
        self,
        product_id: int,
        keyword: str,
        active_ids: set[str] | None,
        limit: int,
    ) -> list[ParentChunk]:
        """章节过滤落空时的兜底：按关键词直查父块正文。

        多取 3 倍再按 active_parent_ids 过滤截断，保证与检索同一套可见性规则。
        """
        result = await self.session.scalars(
            select(ParentChunk)
            .where(
                ParentChunk.product_id == product_id,
                ParentChunk.content.ilike(f"%{keyword}%"),
            )
            .limit(limit * 3)
        )
        chunks = list(result.all())
        if active_ids is not None:
            chunks = [chunk for chunk in chunks if str(chunk.id) in active_ids]
        return chunks[:limit]


class RagIngestStateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, product_id: int) -> RagIngestState | None:
        return await self.session.get(RagIngestState, product_id)

    def create(self, state: RagIngestState) -> None:
        self.session.add(state)
