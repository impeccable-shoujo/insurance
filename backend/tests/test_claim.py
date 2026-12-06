from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from core.exceptions import BadRequestError
from modules.claim.exceptions import (
    ClaimNotFoundError,
    PolicyNotActiveError,
    PolicyNotFoundError,
)
from modules.claim.schemas import ClaimCreate
from modules.claim.service import ClaimService


async def noop(*args, **kwargs):
    return None


def make_policy(status="active", user_id=1):
    return SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        product_id=6,
        policy_number="POL-TEST-0001",
        status=status,
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def make_service(policy=None, claims=None, existing_numbers=None):
    service = ClaimService(SimpleNamespace())
    service.session.commit = noop
    service.session.rollback = noop
    service.session.refresh = noop
    service.session.add = lambda claim: None

    async def find_owned(policy_id, user_id):
        return policy

    async def list_owned(user_id):
        return claims or []

    async def exists_by_number(number):
        return number in (existing_numbers or set())

    service.policies.find_owned = find_owned
    service.policies.list_owned = list_owned
    service.claims.list_owned = list_owned
    service.claims.exists_by_number = exists_by_number
    service.claims.add = noop
    return service


@pytest.mark.asyncio
async def test_submit_claim_creates_number_and_uses_policy_data():
    policy = make_policy()
    service = make_service(policy=policy)
    data = ClaimCreate(
        policy_id=policy.id,
        claim_type="medical",
        amount="1500.00",
        description="住院费用",
    )

    claim = await service.submit_claim(1, data)

    assert claim.policy_id == policy.id
    assert claim.product_id == policy.product_id
    assert claim.user_id == 1
    assert claim.status == "submitted"
    assert claim.claim_number.startswith("CLM-")
    assert claim.claim_number.endswith("-0001")


@pytest.mark.asyncio
async def test_submit_claim_skips_existing_number():
    policy = make_policy()
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    service = make_service(policy=policy, existing_numbers={f"CLM-{date_part}-0001"})
    data = ClaimCreate(policy_id=policy.id, claim_type="accident")

    claim = await service.submit_claim(1, data)

    assert claim.claim_number.endswith("-0002")


@pytest.mark.asyncio
async def test_submit_claim_rejects_foreign_policy():
    service = make_service(policy=None)
    data = ClaimCreate(policy_id=uuid4(), claim_type="medical")

    with pytest.raises(PolicyNotFoundError):
        await service.submit_claim(1, data)


@pytest.mark.asyncio
async def test_submit_claim_rejects_inactive_policy():
    policy = make_policy(status="expired")
    service = make_service(policy=policy)
    data = ClaimCreate(policy_id=policy.id, claim_type="medical")

    with pytest.raises(PolicyNotActiveError):
        await service.submit_claim(1, data)


@pytest.mark.asyncio
async def test_submit_claim_rejects_unknown_type():
    policy = make_policy()
    service = make_service(policy=policy)
    data = ClaimCreate(policy_id=policy.id, claim_type="unknown")

    with pytest.raises(BadRequestError):
        await service.submit_claim(1, data)


@pytest.mark.asyncio
async def test_get_claim_rejects_foreign_claim():
    service = make_service()
    service.claims.find_owned = lambda claim_id, user_id: noop()

    with pytest.raises(ClaimNotFoundError):
        await service.get_claim(uuid4(), 1)


@pytest.mark.asyncio
async def test_find_claimable_policies_only_active():
    active = make_policy(status="active")
    expired = make_policy(status="expired")
    service = make_service()
    service.policies.list_owned = lambda user_id: _return([active, expired])

    result = await service.find_claimable_policies(1)

    assert result == [active]


async def _return(value):
    return value
