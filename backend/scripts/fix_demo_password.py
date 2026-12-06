import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.security import hash_password, verify_password
from infra.database import AsyncSessionFactory, close_db

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "123456"


async def fix_demo_password() -> None:
    async with AsyncSessionFactory() as session:
        result = await session.execute(
            text("SELECT password_hash FROM users WHERE username = :name"),
            {"name": DEMO_USERNAME},
        )
        row = result.fetchone()
        if row is None:
            print(f"用户 {DEMO_USERNAME} 不存在，跳过")
            return

        current_hash = row[0]
        if current_hash.startswith("$argon2") and verify_password(DEMO_PASSWORD, current_hash):
            print("demo 用户密码已是有效 argon2 哈希，无需修改")
            return

        await session.execute(
            text(
                "UPDATE users SET password_hash = :pwd, updated_at = NOW() "
                "WHERE username = :name"
            ),
            {"pwd": hash_password(DEMO_PASSWORD), "name": DEMO_USERNAME},
        )
        await session.commit()
        print("demo 用户密码哈希已更新")


async def main() -> None:
    try:
        await fix_demo_password()
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
