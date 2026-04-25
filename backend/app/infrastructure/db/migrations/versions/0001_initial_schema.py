"""initial schema + seed categories

Revision ID: 0001
Revises:
Create Date: 2026-04-22
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Extensiones
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    # allowed_users
    op.create_table(
        "allowed_users",
        sa.Column("email",          sa.String(),  primary_key=True),
        sa.Column("role",           sa.String(10), nullable=False, server_default="user"),
        sa.Column("is_active",      sa.Boolean(),  nullable=False, server_default="true"),
        sa.Column("added_at",       sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("added_by_email", sa.String()),
        sa.Column("revoked_at",     sa.DateTime(timezone=True)),
        sa.Column("notes",          sa.Text()),
    )

    # users
    op.create_table(
        "users",
        sa.Column("id",           postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("email",        sa.String(),  unique=True, nullable=False),
        sa.Column("display_name", sa.String()),
        sa.Column("avatar_url",   sa.String()),
        sa.Column("role",         sa.String(10), nullable=False, server_default="user"),
        sa.Column("created_at",   sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at",   sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )

    # categories
    op.create_table(
        "categories",
        sa.Column("id",           sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code",         sa.String(50), unique=True, nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("icon_class",   sa.String(50)),
        sa.Column("sort_order",   sa.Integer(), server_default="0"),
    )

    # jobs
    op.create_table(
        "jobs",
        sa.Column("id",              postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id",         postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("type",            sa.String(10), nullable=False),
        sa.Column("status",          sa.String(20), nullable=False, server_default="pending"),
        sa.Column("total_items",     sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_items",    sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at",      sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("started_at",      sa.DateTime(timezone=True)),
        sa.Column("completed_at",    sa.DateTime(timezone=True)),
        sa.Column("error_message",   sa.Text()),
    )

    # job_items
    op.create_table(
        "job_items",
        sa.Column("id",             postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id",         postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("user_id",        postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("source_url",     sa.Text(), nullable=False),
        sa.Column("status",         sa.String(20), nullable=False, server_default="pending"),
        sa.Column("gcs_video_path", sa.Text()),
        sa.Column("attempts",       sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message",  sa.Text()),
        sa.Column("created_at",     sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at",     sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_job_items_job_status", "job_items", ["job_id", "status"])

    # videos
    op.create_table(
        "videos",
        sa.Column("id",               postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id",          postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("job_item_id",      postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("job_items.id"), nullable=False, unique=True),
        sa.Column("category_id",      sa.Integer(), sa.ForeignKey("categories.id"), nullable=False),
        sa.Column("source_url",       sa.Text(), nullable=False),
        sa.Column("gcs_video_path",   sa.Text(), nullable=False),
        sa.Column("summary",          sa.Text(), nullable=False, server_default=""),
        sa.Column("transcription",    sa.Text(), nullable=False, server_default=""),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("size_bytes",       sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("created_at",       sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_videos_user_cat_created", "videos",
                    ["user_id", "category_id", "created_at"])

    # books
    op.create_table(
        "books",
        sa.Column("id",               postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("title_normalized", sa.String(), unique=True, nullable=False),
        sa.Column("title",            sa.Text(), nullable=False),
        sa.Column("author",           sa.Text(), nullable=False, server_default=""),
        sa.Column("amazon_url",       sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at",       sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )

    # video_books
    op.create_table(
        "video_books",
        sa.Column("video_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("videos.id"), primary_key=True),
        sa.Column("book_id",  postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("books.id"), primary_key=True),
    )

    # user_books
    op.create_table(
        "user_books",
        sa.Column("user_id",        postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("book_id",        postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("books.id"), primary_key=True),
        sa.Column("first_found_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_user_books_user_found", "user_books", ["user_id", "first_found_at"])

    # alerts_pending
    op.create_table(
        "alerts_pending",
        sa.Column("id",           postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_item_id",  postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("job_items.id")),
        sa.Column("source_url",   sa.Text()),
        sa.Column("user_id",      postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id")),
        sa.Column("error_detail", sa.Text()),
        sa.Column("sent",         sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at",   sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )

    # failed_tasks
    op.create_table(
        "failed_tasks",
        sa.Column("id",          postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_item_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("job_items.id")),
        sa.Column("payload",     sa.Text()),
        sa.Column("error",       sa.Text()),
        sa.Column("created_at",  sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )

    # canary_runs
    op.create_table(
        "canary_runs",
        sa.Column("id",         postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("status",     sa.String(20), nullable=False),
        sa.Column("error",      sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("ended_at",   sa.DateTime(timezone=True)),
    )

    # ── Seed categorías ───────────────────────────────────────────────────────
    op.bulk_insert(
        sa.table(
            "categories",
            sa.column("code", sa.String),
            sa.column("display_name", sa.String),
            sa.column("icon_class", sa.String),
            sa.column("sort_order", sa.Integer),
        ),
        [
            {"code": "general",      "display_name": "General",      "icon_class": "bi-film",       "sort_order": 0},
            {"code": "ejercicio",    "display_name": "Ejercicio",     "icon_class": "bi-activity",   "sort_order": 1},
            {"code": "programacion", "display_name": "Programación",  "icon_class": "bi-code-slash", "sort_order": 2},
            {"code": "donde_comer",  "display_name": "Donde Comer",   "icon_class": "bi-cup-hot",    "sort_order": 3},
            {"code": "dieta",        "display_name": "Dieta",          "icon_class": "bi-apple",      "sort_order": 4},
            {"code": "que_ver",      "display_name": "Que Ver",        "icon_class": "bi-tv",         "sort_order": 5},
            {"code": "viajes",       "display_name": "Viajes",         "icon_class": "bi-airplane",   "sort_order": 6},
            {"code": "diversion",    "display_name": "Diversión",      "icon_class": "bi-balloon",    "sort_order": 7},
        ],
    )


def downgrade() -> None:
    op.drop_table("canary_runs")
    op.drop_table("failed_tasks")
    op.drop_table("alerts_pending")
    op.drop_index("ix_user_books_user_found", "user_books")
    op.drop_table("user_books")
    op.drop_table("video_books")
    op.drop_table("books")
    op.drop_index("ix_videos_user_cat_created", "videos")
    op.drop_table("videos")
    op.drop_index("ix_job_items_job_status", "job_items")
    op.drop_table("job_items")
    op.drop_table("jobs")
    op.drop_table("categories")
    op.drop_table("users")
    op.drop_table("allowed_users")
