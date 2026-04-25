"""Fábrica de sesiones SQLAlchemy async."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Callable, Coroutine, Any

import asyncpg
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from ...core.config import get_settings


def make_asyncpg_creator(database_url: str) -> Callable[[], Coroutine[Any, Any, asyncpg.Connection]]:
    """Retorna un async creator que conecta vía asyncpg usando su propio parser de DSN.

    El problema: SQLAlchemy parsea la URL y sobreescribe ``host`` con ``''``
    (vacío, porque la URL tiene ``@/dbname``), lo que hace que asyncpg intente
    TCP a 127.0.0.1 en lugar del socket Unix de Cloud SQL.

    La solución: ``async_creator`` bypasea el parseo de SQLAlchemy por completo.
    asyncpg parsea el DSN de forma nativa y soporta ``?host=/cloudsql/…``
    como directorio de socket Unix.
    """
    # asyncpg usa esquema "postgresql://", no "postgresql+asyncpg://"
    dsn = database_url.replace("postgresql+asyncpg://", "postgresql://")

    async def creator() -> asyncpg.Connection:
        print("DSN:", dsn)
        return await asyncpg.connect(dsn=dsn, host="/cloudsql/personales-460303:us-central1:fbf-dev-pg")
        return await asyncpg.connect(dsn=dsn)

    return creator


_engine = None
_session_factory: async_sessionmaker | None = None


def _get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        creator = make_asyncpg_creator(settings.database_url)
        _engine = create_async_engine(
            "postgresql+asyncpg://",
            async_creator=creator,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
            echo=(settings.environment == "dev"),
        )
    return _engine


def _get_factory() -> async_sessionmaker:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=_get_engine(),
            expire_on_commit=False,
            class_=AsyncSession,
        )
    return _session_factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependencia FastAPI: provee una sesión y hace commit/rollback automático."""
    async with _get_factory()() as session:
        async with session.begin():
            yield session
