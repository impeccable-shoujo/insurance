from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from common.schema import BaseSchema

CLAIM_TYPES = ("medical", "accident", "critical_illness", "life")


class PolicyResponse(BaseSchema):
    id: UUID
    policy_number: str
    product_id: int
    status: str
    effective_at: datetime
    expires_at: datetime | None = None


class ClaimCreate(BaseModel):
    policy_id: UUID
    claim_type: str = Field(description="理赔类型：medical/accident/critical_illness/life")
    amount: Decimal | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=1000)


class ClaimResponse(BaseSchema):
    id: UUID
    claim_number: str | None = None
    policy_id: UUID | None = None
    product_id: int | None = None
    claim_type: str
    amount: Decimal | None = None
    description: str | None = None
    status: str
    submitted_at: datetime
    updated_at: datetime
