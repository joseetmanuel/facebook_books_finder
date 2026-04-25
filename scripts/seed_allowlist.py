#!/usr/bin/env python3
"""
Inserta el email admin inicial en la tabla allowed_users.

Uso:
    cd backend
    python ../scripts/seed_allowlist.py

Variables de entorno requeridas (o en .env):
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
    o CLOUD_SQL_CONN para Cloud SQL
"""
from __future__ import annotations

import asyncio
import os
import sys

# Asegurar que el paquete 'app' sea importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/backend")

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.core.config import get_settings
from app.infrastructure.db.models import AllowedUserModel

ADMIN_EMAIL = "joseetmanuel@gmail.com"
ADMIN_ROLE = "admin"


async def seed():
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with factory() as session:
        async with session.begin():
            from sqlalchemy import select
            result = await session.execute(
                select(AllowedUserModel).where(AllowedUserModel.email == ADMIN_EMAIL)
            )
            existing = result.scalar_one_or_none()

            if existing:
                if not existing.is_active:
                    existing.is_active = True
                    existing.role = ADMIN_ROLE
                    print(f"✓ Reactivado: {ADMIN_EMAIL} (role={ADMIN_ROLE})")
                else:
                    print(f"ℹ Ya existe activo: {ADMIN_EMAIL} (role={existing.role})")
            else:
                session.add(AllowedUserModel(
                    email=ADMIN_EMAIL,
                    role=ADMIN_ROLE,
                    added_by_email="seed_script",
                    notes="Admin inicial — seeded automáticamente",
                ))
                print(f"✓ Insertado: {ADMIN_EMAIL} (role={ADMIN_ROLE})")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
