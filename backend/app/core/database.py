import ssl
from collections.abc import AsyncGenerator
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy ORM models."""


def prepare_async_database_url(database_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize Postgres URLs for asyncpg and extract SSL / pooler connect_args."""
    url = database_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    connect_args: dict[str, Any] = {}
    if url.startswith("postgresql+asyncpg://"):
        parts = urlsplit(url)
        query_items = parse_qsl(parts.query, keep_blank_values=True)
        filtered_items: list[tuple[str, str]] = []
        sslmode_val: str | None = None

        for key, value in query_items:
            lower_key = key.lower()
            if lower_key == "sslmode":
                sslmode_val = value.lower()
            elif lower_key == "channel_binding":
                continue
            else:
                filtered_items.append((key, value))

        if sslmode_val and sslmode_val != "disable":
            if sslmode_val in ("verify-ca", "verify-full"):
                connect_args["ssl"] = ssl.create_default_context()
            else:
                connect_args["ssl"] = "require"

        if parts.hostname and "-pooler" in parts.hostname:
            connect_args["statement_cache_size"] = 0

        url = urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(filtered_items), parts.fragment)
        )

    return url, connect_args


def create_engine_from_url(database_url: str) -> AsyncEngine:
    """Create an async SQLAlchemy engine configured for Postgres or SQLite."""
    normalized_url, connect_args = prepare_async_database_url(database_url)
    is_sqlite = normalized_url.startswith("sqlite")
    kwargs: dict[str, Any] = {"echo": False, "future": True}
    if connect_args:
        kwargs["connect_args"] = connect_args
    if not is_sqlite:
        kwargs["pool_pre_ping"] = True
    engine = create_async_engine(normalized_url, **kwargs)
    if is_sqlite:
        @event.listens_for(engine.sync_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


engine: AsyncEngine = create_engine_from_url(settings.DATABASE_URL)
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session per request."""
    async with async_session_factory() as session:
        yield session
