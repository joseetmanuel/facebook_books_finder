"""Alembic env.py — soporta migraciones async con asyncpg."""
from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

# Importar los modelos para que Alembic los detecte
from app.infrastructure.db.models import Base  # noqa: F401
from app.core.config import get_settings
from app.infrastructure.db.database import make_asyncpg_creator

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_sync_url() -> str:
    """URL sync (psycopg2) — solo para el modo offline (generación de SQL)."""
    return get_settings().database_url.replace("+asyncpg", "+psycopg2")


def run_migrations_offline() -> None:
    url = get_sync_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # make_asyncpg_creator bypasea el parseo de URL de SQLAlchemy y deja que
    # asyncpg resuelva ?host=/cloudsql/… como socket Unix de Cloud SQL.
    creator = make_asyncpg_creator(get_settings().database_url)
    connectable = create_async_engine(
        "postgresql+asyncpg://",
        async_creator=creator,
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
