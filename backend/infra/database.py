from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from common.models import Base
from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)


engine = create_async_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
AsyncSessionFactory = SessionLocal


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.execute(text("SELECT 1"))
        await connection.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "token_version INTEGER NOT NULL DEFAULT 0"
            )
        )
        await connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS rag_ingest_state ("
                "product_id BIGINT PRIMARY KEY, "
                "active_parent_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[], "
                "pending_parent_ids TEXT[], "
                "status VARCHAR(20) NOT NULL DEFAULT 'active', "
                "error TEXT, "
                "updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP"
                ")"
            )
        )
    logger.info("database connection ready")


async def close_db() -> None:
    await engine.dispose()
    logger.info("database connection closed")


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
