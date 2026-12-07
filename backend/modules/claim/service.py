from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import BadRequestError
from modules.claim.exceptions import (
    ClaimNotFoundError,
    PolicyNotActiveError,
    PolicyNotFoundError,
)
from modules.claim.models import Claim, Policy
from modules.claim.repository import ClaimRepository, PolicyRepository
from modules.claim.schemas import CLAIM_TYPES, ClaimCreate

# 报案号冲突时的重试次数：并发下可能撞号，唯一索引会兜底
CLAIM_NUMBER_ATTEMPTS = 5


class ClaimService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.policies = PolicyRepository(session)
        self.claims = ClaimRepository(session)

    async def list_policies(self, user_id: int) -> list[Policy]:
        return await self.policies.list_owned(user_id)

    async def list_claims(self, user_id: int) -> list[Claim]:
        return await self.claims.list_owned(user_id)

    async def get_claim(self, claim_id: UUID, user_id: int) -> Claim:
        claim = await self.claims.find_owned(claim_id, user_id)
        if claim is None:
            raise ClaimNotFoundError
        return claim

    async def submit_claim(self, user_id: int, data: ClaimCreate) -> Claim:
        if data.claim_type not in CLAIM_TYPES:
            raise BadRequestError(f"不支持的理赔类型：{data.claim_type}")

        policy = await self.policies.find_owned(data.policy_id, user_id)
        if policy is None:
            raise PolicyNotFoundError
        if policy.status != "active":
            raise PolicyNotActiveError

        # 先取号再插入；并发撞号时由 uk_claims_claim_number 唯一索引拦下并重试，
        # 而不是把 IntegrityError 直接变成 500。
        for _ in range(CLAIM_NUMBER_ATTEMPTS):
            claim = Claim(
                id=uuid4(),
                user_id=user_id,
                policy_id=policy.id,
                product_id=policy.product_id,
                claim_number=await self._generate_claim_number(),
                claim_type=data.claim_type,
                amount=data.amount,
                description=data.description,
                status="submitted",
                submitted_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
            try:
                await self.claims.add(claim)
                await self.session.commit()
            except IntegrityError:
                await self.session.rollback()
                continue
            await self.session.refresh(claim)
            return claim

        raise RuntimeError("理赔报案编号连续冲突，请稍后重试")

    async def _generate_claim_number(self) -> str:
        date_part = datetime.now(UTC).strftime("%Y%m%d")
        prefix = f"CLM-{date_part}-"
        latest = await self.claims.latest_number(prefix)
        sequence = 1
        if latest and latest.startswith(prefix):
            suffix = latest[len(prefix) :]
            if suffix.isdigit():
                sequence = int(suffix) + 1
        return f"{prefix}{sequence:04d}"

    async def find_claimable_policies(self, user_id: int) -> list[Policy]:
        policies = await self.policies.list_owned(user_id)
        return [p for p in policies if p.status == "active"]