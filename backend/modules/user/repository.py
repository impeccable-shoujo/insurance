from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.user.models import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_account(self, account: str) -> User | None:
        return await self.session.scalar(
            select(User).where(
                or_(User.username == account, User.email == account),
                User.status == "active",
            )
        )

    async def find_by_id(self, user_id: int) -> User | None:
        return await self.session.scalar(
            select(User).where(User.id == user_id, User.status == "active")
        )

    async def exists_by_username_or_email(self, username: str, email: str) -> bool:
        result = await self.session.scalar(
            select(User.id).where(
                or_(User.username == username, User.email == email)
            ).limit(1)
        )
        return result is not None

    async def add(self, user: User) -> None:
        self.session.add(user)
