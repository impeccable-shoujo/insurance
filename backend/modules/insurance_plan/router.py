from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from infra.database import get_session
from modules.insurance_plan.schemas import (
    InsurancePlanItemResponse,
    InsurancePlanResponse,
    MarkInsuredResponse,
)
from modules.insurance_plan.service import InsurancePlanService
from modules.user.dependencies import CurrentUserId

router = APIRouter(prefix="/insurance-plans", tags=["保险方案"])


def get_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InsurancePlanService:
    return InsurancePlanService(session)


@router.get("/{plan_id}", response_model=InsurancePlanResponse)
async def get_insurance_plan(
    plan_id: UUID,
    user_id: CurrentUserId,
    service: Annotated[InsurancePlanService, Depends(get_service)],
) -> InsurancePlanResponse:
    plan = await service.get_owned_plan(plan_id, user_id)
    items = await service.list_plan_items(plan_id)
    return InsurancePlanResponse(
        id=plan.id,
        plan_name=plan.plan_name,
        summary=plan.summary,
        insured_profile=plan.insured_profile,
        annual_premium_budget=plan.annual_premium_budget,
        status=plan.status,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        items=[InsurancePlanItemResponse.model_validate(item) for item in items],
    )


@router.patch(
    "/{plan_id}/items/{item_id}/insured",
    response_model=MarkInsuredResponse,
)
async def mark_plan_item_insured(
    plan_id: UUID,
    item_id: UUID,
    user_id: CurrentUserId,
    service: Annotated[InsurancePlanService, Depends(get_service)],
) -> MarkInsuredResponse:
    return await service.mark_item_insured(plan_id, item_id, user_id)
