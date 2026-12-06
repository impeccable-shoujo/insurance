from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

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

        items = await self.repository.list_items(plan_id)
        insured_count = sum(1 for current in items if current.status == "insured")
        plan.status = "insured" if insured_count == len(items) else "applying"

        await self.session.commit()
        return MarkInsuredResponse(
            plan_id=plan_id,
            item_id=item_id,
            item_status=item.status,
            plan_status=plan.status,
        )
