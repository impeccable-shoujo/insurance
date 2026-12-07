from decimal import Decimal

from pydantic import field_serializer, field_validator

from common.schema import BaseSchema


class ProductResponse(BaseSchema):
    """产品对外结构。

    金额字段在服务端统一用 Decimal（与 claim / insurance_plan 一致），
    序列化时显式转成 float，保持前端拿到的仍然是 JSON number，不改变既有契约。
    """

    id: int
    name: str
    clause_name: str
    category: str
    insurer: str
    image_url: str | None = None
    description: str = ""
    min_premium: Decimal = Decimal("0")
    max_premium: Decimal | None = None
    target_group: str = ""
    highlights: list[str] = []
    status: str

    @field_validator("description", "target_group", mode="before")
    @classmethod
    def empty_text(cls, value):
        return "" if value is None else value

    @field_validator("min_premium", mode="before")
    @classmethod
    def empty_premium(cls, value):
        return Decimal("0") if value is None else value

    @field_validator("highlights", mode="before")
    @classmethod
    def empty_highlights(cls, value):
        return [] if value is None else value

    @field_serializer("min_premium")
    def serialize_min_premium(self, value: Decimal) -> float:
        return float(value)

    @field_serializer("max_premium")
    def serialize_max_premium(self, value: Decimal | None) -> float | None:
        return None if value is None else float(value)