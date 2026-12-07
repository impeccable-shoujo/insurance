from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from modules.claim.models import Policy
from modules.claim.repository import PolicyRepository
from modules.insurance_plan.exceptions import (
    InsurancePlanItemNotFoundError,
    InsurancePlanNotFoundError,
)
from modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from modules.insurance_plan.repository import InsurancePlanRepository
from modules.insurance_plan.schemas import (
    InsurancePlanCreate,
    MarkInsuredResponse,
)


def generate_policy_number(now: datetime | None = None) -> str:
    """生成保单号：POL-YYYYMMDD-XXXXXXXX。

    后缀取 UUID4 前 8 位，不依赖「当日序号」这类需要跨请求协调的状态，
    因此并发投保不会撞号（碰撞概率 1/2^32，且 policies.policy_number 有唯一约束兜底）。
    """
    moment = now or datetime.now(UTC)
    return f"POL-{moment:%Y%m%d}-{uuid4().hex[:8].upper()}"


class InsurancePlanService:
    def __init__(self, session: AsyncSession):
        self.repository = InsurancePlanRepository(session)
        self.session = session

    async def create_plan(self, user_id: int, data: InsurancePlanCreate) -> UUID:
        try:
            plan = await self.repository.create(user_id, data)
            await self.session.commit()
            return plan.id
        except Exception:
            await self.session.rollback()
            raise

    async def get_owned_plan(self, plan_id: UUID, user_id: int) -> InsurancePlan:
        plan = await self.repository.find_owned(plan_id, user_id)
        if plan is None:
            raise InsurancePlanNotFoundError
        return plan

    async def list_plan_items(self, plan_id: UUID) -> list[InsurancePlanItem]:
        return await self.repository.list_items(plan_id)

    async def mark_item_insured(
        self, plan_id: UUID, item_id: UUID, user_id: int
    ) -> MarkInsuredResponse:
        plan = await self.repository.find_owned(plan_id, user_id, for_update=True)
        if plan is None:
            raise InsurancePlanNotFoundError

        item = await self.repository.find_plan_item(plan_id, item_id)
        if item is None:
            raise InsurancePlanItemNotFoundError

        if item.status != "insured":
            item.status = "insured"
            await self.session.flush()
            self._issue_policy(user_id=user_id, item=item)

        items = await self.repository.list_items(plan_id)
        insured_count = sum(1 for current in items if current.status == "insured")
        plan.status = "insured" if items and insured_count == len(items) else "applying"

        await self.session.commit()
        return MarkInsuredResponse(
            plan_id=plan_id,
            item_id=item_id,
            item_status=item.status,
            plan_status=plan.status,
        )

    def _issue_policy(self, user_id: int, item: InsurancePlanItem) -> Policy:
        """投保成功的落库动作：为方案项生成一张有效保单。

        没有这一步，「投保成功」就只是一个状态位——用户在理赔页永远看不到新保单。
        只在 uninsured → insured 的单向流转里调用，因此重复点击不会重复出单。
        """
        now = datetime.now(UTC)
        policy = Policy(
            id=uuid4(),
            user_id=user_id,
            product_id=item.product_id,
            policy_number=generate_policy_number(now),
            status="active",
            effective_at=now,
            expires_at=None,
        )
        PolicyRepository(self.session).add(policy)
        return policy