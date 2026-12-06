from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from infra.database import get_session
from modules.claim.schemas import ClaimCreate, ClaimResponse, PolicyResponse
from modules.claim.service import ClaimService
from modules.user.dependencies import CurrentUserId

router = APIRouter(prefix="/claims", tags=["理赔服务"])


def get_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ClaimService:
    return ClaimService(session)


@router.get("/policies", response_model=list[PolicyResponse])
async def list_policies(
    user_id: CurrentUserId,
    service: Annotated[ClaimService, Depends(get_service)],
) -> list[PolicyResponse]:
    policies = await service.list_policies(user_id)
    return [PolicyResponse.model_validate(p) for p in policies]


@router.get("", response_model=list[ClaimResponse])
async def list_claims(
    user_id: CurrentUserId,
    service: Annotated[ClaimService, Depends(get_service)],
) -> list[ClaimResponse]:
    claims = await service.list_claims(user_id)
    return [ClaimResponse.model_validate(c) for c in claims]


@router.post("", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
async def submit_claim(
    body: ClaimCreate,
    user_id: CurrentUserId,
    service: Annotated[ClaimService, Depends(get_service)],
) -> ClaimResponse:
    claim = await service.submit_claim(user_id, body)
    return ClaimResponse.model_validate(claim)


@router.get("/{claim_id}", response_model=ClaimResponse)
async def get_claim(
    claim_id: UUID,
    user_id: CurrentUserId,
    service: Annotated[ClaimService, Depends(get_service)],
) -> ClaimResponse:
    claim = await service.get_claim(claim_id, user_id)
    return ClaimResponse.model_validate(claim)
