from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import InvalidCredentialsError, UserConflictError
from core.security import hash_password, verify_password
from modules.user.models import User
from modules.user.repository import UserRepository
from modules.user.schemas import RegisterRequest


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = UserRepository(session)

    async def authenticate(self, account: str, password: str) -> User:
        user = await self.repository.find_by_account(account)
        if user is None or not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()
        return user

    async def register(self, data: RegisterRequest) -> User:
        if await self.repository.exists_by_username_or_email(data.username, data.email):
            raise UserConflictError()

        user = User(
            username=data.username,
            email=data.email,
            password_hash=hash_password(data.password),
            display_name=data.display_name or data.username,
            status="active",
        )
        await self.repository.add(user)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise UserConflictError() from exc
        await self.session.refresh(user)
        return user

    async def get_by_id(self, user_id: int) -> User:
        return await self.repository.find_by_id(user_id)

    async def invalidate_tokens(self, user_id: int) -> None:
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(token_version=User.token_version + 1)
        )
        await self.session.commit()
