import asyncio
from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)

APP_ROOT = Path(__file__).resolve().parents[1]

engine = create_async_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
AsyncSessionFactory = SessionLocal


def alembic_config():
    # alembic 导入时会注册插件并打 INFO 日志；只在真正需要打基线时才导入，
    # 避免每次 import main 都刷一遍 alembic.runtime.plugins 的日志。
    from alembic.config import Config

    config = Config(APP_ROOT / "alembic.ini")
    config.set_main_option("script_location", str(APP_ROOT / "migrations"))
    return config


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.execute(text("SELECT 1"))
        await _sync_migrations(connection)
    logger.info("database connection ready")


async def _sync_migrations(connection: Connection) -> None:
    """存量库打 alembic 基线；后续增量变更通过 alembic upgrade head 应用。

    全量 schema 由 deploy/postgres/init/*.sql 在空数据卷上创建，
    因此这里不做任何 DDL，只保证 alembic_version 存在。
    """
    has_version_table = await connection.scalar(
        text("SELECT to_regclass('public.alembic_version') IS NOT NULL")
    )
    if has_version_table:
        return
    from alembic import command

    # command.* 为同步 API 且内部自建引擎，放到工作线程执行避免阻塞事件循环
    await asyncio.to_thread(command.stamp, alembic_config(), "head")
    logger.info("alembic baseline stamped: schema provisioned outside alembic")


async def close_db() -> None:
    await engine.dispose()
    logger.info("database connection closed")


async def get_session() -> AsyncGenerator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
