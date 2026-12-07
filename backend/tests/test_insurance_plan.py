from types import SimpleNamespace
from uuid import uuid4

import pytest

from modules.insurance_plan.exceptions import (
    InsurancePlanItemNotFoundError,
    InsurancePlanNotFoundError,
)
from modules.insurance_plan.service import InsurancePlanService


class FakeRepository:
    def __init__(self, plan, items, item_lookup=None) -> None:
        self.plan = plan
        self.items = items
        self.item_lookup = item_lookup
        self.owned_queries: list[tuple] = []

    async def find_owned(self, plan_id, user_id, *, for_update=False):
        self.owned_queries.append((plan_id, user_id, for_update))
        return self.plan

    async def find_plan_item(self, plan_id, item_id):
        if hasattr(self, "item_missing") and self.item_missing:
            return None
        return self.item_lookup if self.item_lookup is not None else self.items[0]

    async def list_items(self, plan_id):
        return self.items


class FakeSession:
    def __init__(self) -> None:
        self.flushed = 0
        self.committed = 0
        self.added: list = []

    def add(self, instance) -> None:
        self.added.append(instance)

    async def flush(self):
        self.flushed += 1

    async def commit(self):
        self.committed += 1


def make_service(plan, items, item_lookup=None) -> tuple[InsurancePlanService, FakeRepository, FakeSession]:
    session = FakeSession()
    repository = FakeRepository(plan, items, item_lookup)
    service = InsurancePlanService.__new__(InsurancePlanService)
    service.session = session
    service.repository = repository
    return service, repository, session


def make_item(status: str, product_id: int = 6) -> SimpleNamespace:
    return SimpleNamespace(id=uuid4(), status=status, product_id=product_id)


@pytest.mark.asyncio
async def test_get_plan_requires_ownership() -> None:
    service, repository, _ = make_service(None, [])
    repository.plan = None
    plan_id = uuid4()

    with pytest.raises(InsurancePlanNotFoundError):
        await service.get_owned_plan(plan_id, 99)

    assert repository.owned_queries == [(plan_id, 99, False)]


@pytest.mark.asyncio
async def test_get_plan_returns_owned_plan() -> None:
    plan = SimpleNamespace(id=uuid4())
    service, _, _ = make_service(plan, [])

    assert await service.get_owned_plan(plan.id, 1) is plan


@pytest.mark.asyncio
async def test_mark_item_insured_rejects_foreign_plan() -> None:
    service, repository, session = make_service(None, [])
    plan_id, item_id = uuid4(), uuid4()

    with pytest.raises(InsurancePlanNotFoundError):
        await service.mark_item_insured(plan_id, item_id, 99)

    assert repository.owned_queries[0][2] is True
    assert session.committed == 0


@pytest.mark.asyncio
async def test_mark_item_insured_rejects_foreign_item() -> None:
    plan = SimpleNamespace(id=uuid4(), status="uninsured")
    service, _, session = make_service(plan, [make_item("uninsured")])
    service.repository.item_missing = True

    with pytest.raises(InsurancePlanItemNotFoundError):
        await service.mark_item_insured(plan.id, uuid4(), 1)

    assert session.committed == 0


@pytest.mark.asyncio
async def test_single_item_marks_plan_fully_insured() -> None:
    plan = SimpleNamespace(id=uuid4(), status="uninsured")
    item = make_item("uninsured")
    service, _, session = make_service(plan, [item], item_lookup=item)

    result = await service.mark_item_insured(plan.id, item.id, 1)

    assert result.item_status == "insured"
    assert result.plan_status == "insured"
    assert plan.status == "insured"
    assert session.committed == 1


@pytest.mark.asyncio
async def test_partial_items_leave_plan_applying() -> None:
    plan = SimpleNamespace(id=uuid4(), status="uninsured")
    first = make_item("insured")
    second = make_item("uninsured")
    third = make_item("uninsured")
    service, _, _ = make_service(plan, [first, second, third], item_lookup=second)

    result = await service.mark_item_insured(plan.id, second.id, 1)

    assert result.plan_status == "applying"
    assert plan.status == "applying"


@pytest.mark.asyncio
async def test_marking_insured_item_is_idempotent() -> None:
    plan = SimpleNamespace(id=uuid4(), status="insured")
    item = make_item("insured")
    service, _, session = make_service(plan, [item], item_lookup=item)

    result = await service.mark_item_insured(plan.id, item.id, 1)

    assert result.item_status == "insured"
    assert result.plan_status == "insured"
    assert session.flushed == 0
    assert session.committed == 1


@pytest.mark.asyncio
async def test_marking_insured_issues_policy_for_user() -> None:
    """投保成功必须落一张保单，否则理赔页查不到新保单（P0-2）。"""
    plan = SimpleNamespace(id=uuid4(), status="uninsured")
    item = make_item("uninsured", product_id=6)
    service, _, session = make_service(plan, [item], item_lookup=item)

    await service.mark_item_insured(plan.id, item.id, 42)

    policies = [instance for instance in session.added if instance.__class__.__name__ == "Policy"]
    assert len(policies) == 1
    policy = policies[0]
    assert policy.user_id == 42
    assert policy.product_id == 6
    assert policy.status == "active"
    assert policy.policy_number.startswith("POL-")
    assert policy.effective_at is not None


@pytest.mark.asyncio
async def test_idempotent_mark_does_not_issue_second_policy() -> None:
    plan = SimpleNamespace(id=uuid4(), status="insured")
    item = make_item("insured")
    service, _, session = make_service(plan, [item], item_lookup=item)

    await service.mark_item_insured(plan.id, item.id, 1)

    assert session.added == []


def test_policy_number_is_unique_per_call() -> None:
    from modules.insurance_plan.service import generate_policy_number

    numbers = {generate_policy_number() for _ in range(200)}
    assert len(numbers) == 200
    for number in numbers:
        assert number.startswith("POL-")
        assert len(number.split("-")) == 3
