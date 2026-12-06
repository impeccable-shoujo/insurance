from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from modules.insurance_plan.schemas import InsurancePlanCreate


class InsurancePlanRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, user_id: int, data: InsurancePlanCreate) -> InsurancePlan:
        item_budgets = [
            item.annual_premium_budget
            for item in data.items
            if item.annual_premium_budget is not None
        ]
        total_budget = sum(item_budgets, Decimal("0")) if item_budgets else None

        plan = InsurancePlan(
            user_id=user_id,
            plan_name=data.plan_name,
            summary=data.summary,
            insured_profile=data.insured_profile,
            annual_premium_budget=total_budget,
        )
        self.session.add(plan)
        await self.session.flush()

        self.session.add_all(
            InsurancePlanItem(
                plan_id=plan.id,
                product_id=item.product_id,
                priority=item.priority,
                recommendation_reason=item.recommendation_reason,
                annual_premium_budget=item.annual_premium_budget,
            )
            for item in data.items
        )
        return plan

    async def find_owned(
        self, plan_id: UUID, user_id: int, *, for_update: bool = False
    ) -> InsurancePlan | None:
        statement = select(InsurancePlan).where(
            InsurancePlan.id == plan_id,
            InsurancePlan.user_id == user_id,
        )
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)

    async def find_plan_item(self, plan_id: UUID, item_id: UUID) -> InsurancePlanItem | None:
        return await self.session.scalar(
            select(InsurancePlanItem).where(
                InsurancePlanItem.id == item_id,
                InsurancePlanItem.plan_id == plan_id,
            )
        )

    async def list_items(self, plan_id: UUID) -> list[InsurancePlanItem]:
        result = await self.session.scalars(
            select(InsurancePlanItem)
            .where(InsurancePlanItem.plan_id == plan_id)
            .order_by(InsurancePlanItem.priority)
        )
        return list(result.all())
