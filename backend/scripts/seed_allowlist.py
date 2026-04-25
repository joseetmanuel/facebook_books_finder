"""
seed_allowlist.py
-----------------
Upserts an email into the allowed_users table.

Usage (as module so Cloud Run Job can call it):
    python -m scripts.seed_allowlist someone@example.com --role admin
    python -m scripts.seed_allowlist someone@example.com --role user
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import pool, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.infrastructure.db.database import make_asyncpg_creator


VALID_ROLES = {"admin", "user"}


async def seed(email: str, role: str) -> None:
    settings = get_settings()
    creator = make_asyncpg_creator(settings.database_url)
    engine = create_async_engine(
        "postgresql+asyncpg://",
        async_creator=creator,
        poolclass=pool.NullPool,
        echo=False,
    )
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    """
                    INSERT INTO allowed_users (email, role)
                    VALUES (:email, :role)
                    ON CONFLICT (email) DO UPDATE
                      SET role      = EXCLUDED.role,
                          is_active = true
                    """
                ),
                {"email": email, "role": role},
            )
        print(f"[seed_allowlist] '{email}' upserted with role='{role}'")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the allowed_users table with an admin or regular user"
    )
    parser.add_argument("email", help="Email address to allow")
    parser.add_argument(
        "--role",
        default="user",
        choices=sorted(VALID_ROLES),
        help="Role to assign (default: user)",
    )
    args = parser.parse_args()

    email = args.email.strip().lower()
    if not email or "@" not in email:
        print(f"[seed_allowlist] Invalid email: '{email}'", file=sys.stderr)
        sys.exit(1)

    asyncio.run(seed(email, args.role))


if __name__ == "__main__":
    main()
