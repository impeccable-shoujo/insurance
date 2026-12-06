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


class RagIngestStateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, product_id: int) -> RagIngestState | None:
        return await self.session.get(RagIngestState, product_id)

    def create(self, state: RagIngestState) -> None:
        self.session.add(state)
