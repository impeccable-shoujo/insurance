from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.claim.models import Claim, Policy


class PolicyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_owned(self, user_id: int) -> list[Policy]:
        result = await self.session.execute(
            select(Policy)
            .where(Policy.user_id == user_id)
            .order_by(Policy.effective_at.desc())
        )
        return list(result.scalars().all())

    async def find_owned(self, policy_id: UUID, user_id: int) -> Policy | None:
        result = await self.session.execute(
            select(Policy).where(Policy.id == policy_id, Policy.user_id == user_id)
        )
        return result.scalar_one_or_none()


class ClaimRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_owned(self, user_id: int) -> list[Claim]:
        result = await self.session.execute(
            select(Claim)
            .where(Claim.user_id == user_id)
            .order_by(Claim.submitted_at.desc())
        )
        return list(result.scalars().all())

    async def find_owned(self, claim_id: UUID, user_id: int) -> Claim | None:
        result = await self.session.execute(
            select(Claim).where(Claim.id == claim_id, Claim.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def exists_by_number(self, claim_number: str) -> bool:
        result = await self.session.execute(
            select(Claim.id).where(Claim.claim_number == claim_number)
        )
        return result.scalar_one_or_none() is not None

    async def add(self, claim: Claim) -> None:
        self.session.add(claim)
