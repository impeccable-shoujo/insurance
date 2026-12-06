from pydantic import field_validator

from common.schema import BaseSchema


class ProductResponse(BaseSchema):
    id: int
    name: str
    clause_name: str
    category: str
    insurer: str
    image_url: str | None = None
    description: str = ""
    min_premium: float = 0
    max_premium: float | None = None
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
        return 0 if value is None else value

    @field_validator("highlights", mode="before")
    @classmethod
    def empty_highlights(cls, value):
        return [] if value is None else value
