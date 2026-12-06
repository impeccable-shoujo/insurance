from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from common.schema import BaseSchema


class LoginRequest(BaseSchema):
    account: str = Field(min_length=1, max_length=160, description="用户名或邮箱")
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(BaseSchema):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[A-Za-z0-9_]+$")
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=6, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip()
        if value.count("@") != 1 or not all(value.split("@")):
            raise ValueError("邮箱格式不正确")
        return value


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    display_name: str | None = None

    model_config = {"from_attributes": True}
