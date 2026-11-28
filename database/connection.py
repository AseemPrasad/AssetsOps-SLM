from typing import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from packages.config import settings

db_url = settings.DATABASE_URL
engine_kwargs = {"echo": False}

if "sqlite" in db_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enforces WAL mode, busy timeout, and synchronous NORMAL for high-concurrency edge SQLite."""
    if "sqlite" in settings.DATABASE_URL:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA busy_timeout=10000;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
        finally:
            cursor.close()


engine = create_async_engine(db_url, **engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Default admin session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# Role-scoped DB session helpers (conceptually separated credentials for production fine-grained access)
async def get_admin_db() -> AsyncGenerator[AsyncSession, None]:
    """Migration / Admin role session with full schema privileges."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_ingestion_db() -> AsyncGenerator[AsyncSession, None]:
    """Telemetry Ingestion write-role session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_app_read_db() -> AsyncGenerator[AsyncSession, None]:
    """Application query read-role session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_audit_append_db() -> AsyncGenerator[AsyncSession, None]:
    """Audit append-only logging session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """Run initial migration table creation."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
