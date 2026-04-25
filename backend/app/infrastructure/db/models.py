"""SQLAlchemy ORM models — separados de domain entities."""
from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Integer,
    BigInteger, String, Text, UniqueConstraint, text,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class AllowedUserModel(Base):
    __tablename__ = "allowed_users"
    email          = Column(String, primary_key=True)   # CITEXT via migration
    role           = Column(String(10), nullable=False, default="user")
    is_active      = Column(Boolean, nullable=False, default=True)
    added_at       = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    added_by_email = Column(String)
    revoked_at     = Column(DateTime(timezone=True))
    notes          = Column(Text)


class UserModel(Base):
    __tablename__ = "users"
    id           = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email        = Column(String, unique=True, nullable=False)
    display_name = Column(String)
    avatar_url   = Column(String)
    role         = Column(String(10), nullable=False, default="user")
    created_at   = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at   = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow,
                          onupdate=datetime.utcnow)

    jobs         = relationship("JobModel",      back_populates="user")
    videos       = relationship("VideoModel",    back_populates="user")
    user_books   = relationship("UserBookModel", back_populates="user")


class CategoryModel(Base):
    __tablename__ = "categories"
    id           = Column(Integer, primary_key=True, autoincrement=True)
    code         = Column(String(50), unique=True, nullable=False)
    display_name = Column(String(100), nullable=False)
    icon_class   = Column(String(50))
    sort_order   = Column(Integer, default=0)

    videos       = relationship("VideoModel", back_populates="category")


class JobModel(Base):
    __tablename__ = "jobs"
    id              = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id         = Column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    type            = Column(String(10), nullable=False)
    status          = Column(String(20), nullable=False, default="pending")
    total_items     = Column(Integer, nullable=False, default=0)
    completed_items = Column(Integer, nullable=False, default=0)
    failed_items    = Column(Integer, nullable=False, default=0)
    created_at      = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    started_at      = Column(DateTime(timezone=True))
    completed_at    = Column(DateTime(timezone=True))
    error_message   = Column(Text)

    user  = relationship("UserModel",    back_populates="jobs")
    items = relationship("JobItemModel", back_populates="job")


class JobItemModel(Base):
    __tablename__ = "job_items"
    id             = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id         = Column(PGUUID(as_uuid=True), ForeignKey("jobs.id"), nullable=False)
    user_id        = Column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    source_url     = Column(Text, nullable=False)
    status         = Column(String(20), nullable=False, default="pending")
    gcs_video_path = Column(Text)
    attempts       = Column(Integer, nullable=False, default=0)
    error_message  = Column(Text)
    created_at     = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at     = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow,
                            onupdate=datetime.utcnow)

    job   = relationship("JobModel",   back_populates="items")
    video = relationship("VideoModel", back_populates="job_item", uselist=False)

    __table_args__ = (Index("ix_job_items_job_status", "job_id", "status"),)


class VideoModel(Base):
    __tablename__ = "videos"
    id               = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id          = Column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    job_item_id      = Column(PGUUID(as_uuid=True), ForeignKey("job_items.id"), nullable=False, unique=True)
    category_id      = Column(Integer, ForeignKey("categories.id"), nullable=False)
    source_url       = Column(Text, nullable=False)
    gcs_video_path   = Column(Text, nullable=False)
    summary          = Column(Text, nullable=False, default="")
    transcription    = Column(Text, nullable=False, default="")
    duration_seconds = Column(Integer, nullable=False, default=0)
    size_bytes       = Column(BigInteger, nullable=False, default=0)
    created_at       = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    user     = relationship("UserModel",      back_populates="videos")
    job_item = relationship("JobItemModel",   back_populates="video")
    category = relationship("CategoryModel",  back_populates="videos")
    books    = relationship("VideoBookModel", back_populates="video")

    __table_args__ = (
        Index("ix_videos_user_cat_created", "user_id", "category_id", "created_at"),
    )


class BookModel(Base):
    __tablename__ = "books"
    id               = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title_normalized = Column(String, unique=True, nullable=False)  # CITEXT via migration
    title            = Column(Text, nullable=False)
    author           = Column(Text, nullable=False, default="")
    amazon_url       = Column(Text, nullable=False, default="")
    created_at       = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    video_books = relationship("VideoBookModel", back_populates="book")
    user_books  = relationship("UserBookModel",  back_populates="book")


class VideoBookModel(Base):
    __tablename__ = "video_books"
    video_id = Column(PGUUID(as_uuid=True), ForeignKey("videos.id"), primary_key=True)
    book_id  = Column(PGUUID(as_uuid=True), ForeignKey("books.id"),  primary_key=True)

    video = relationship("VideoModel", back_populates="books")
    book  = relationship("BookModel",  back_populates="video_books")


class UserBookModel(Base):
    __tablename__ = "user_books"
    user_id       = Column(PGUUID(as_uuid=True), ForeignKey("users.id"), primary_key=True)
    book_id       = Column(PGUUID(as_uuid=True), ForeignKey("books.id"), primary_key=True)
    first_found_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    user = relationship("UserModel", back_populates="user_books")
    book = relationship("BookModel", back_populates="user_books")

    __table_args__ = (Index("ix_user_books_user_found", "user_id", "first_found_at"),)


class AlertsPendingModel(Base):
    __tablename__ = "alerts_pending"
    id           = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_item_id  = Column(PGUUID(as_uuid=True), ForeignKey("job_items.id"))
    source_url   = Column(Text)
    user_id      = Column(PGUUID(as_uuid=True), ForeignKey("users.id"))
    error_detail = Column(Text)
    sent         = Column(Boolean, nullable=False, default=False)
    created_at   = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class FailedTaskModel(Base):
    __tablename__ = "failed_tasks"
    id          = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_item_id = Column(PGUUID(as_uuid=True), ForeignKey("job_items.id"))
    payload     = Column(Text)
    error       = Column(Text)
    created_at  = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CanaryRunModel(Base):
    __tablename__ = "canary_runs"
    id         = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    status     = Column(String(20), nullable=False)  # 'ok' | 'failed'
    error      = Column(Text)
    started_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    ended_at   = Column(DateTime(timezone=True))
