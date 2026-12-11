import datetime
import enum
import uuid
from typing import List, Optional

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class DocumentStatusEnum(str, enum.Enum):
    pending = "pending"
    inProgress = "inProgress"
    failed = "failed"
    success = "success"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    email: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    createdAt: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        server_default=func.now(),
    )
    updatedAt: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
        server_default=func.now(),
    )
    password: Mapped[str] = mapped_column(Text, nullable=False)

    # Relationships
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="user", cascade="all, delete-orphan"
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    userId: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    filePath: Mapped[str] = mapped_column(String, nullable=False)
    fileSize: Mapped[float] = mapped_column(Float, nullable=True)
    thumbnailPath: Mapped[str] = mapped_column(String, nullable=True)
    aiSummary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    aiScore: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[DocumentStatusEnum] = mapped_column(
        Enum(
            DocumentStatusEnum,
            name="documentStatusEnum",
            create_type=False,
        ),
        nullable=False,
        default=DocumentStatusEnum.pending,
        server_default=text("'pending'::\"documentStatusEnum\""),
    )
    createdAt: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        server_default=func.now(),
    )
    updatedAt: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
        server_default=func.now(),
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="documents")
    reviews: Mapped[List["DocumentReview"]] = relationship(
        "DocumentReview", back_populates="document", cascade="all, delete-orphan"
    )


class DocumentReview(Base):
    __tablename__ = "documentReviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    documentId: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id"),
        nullable=False,
    )
    sentence: Mapped[str] = mapped_column(Text, nullable=False)
    aiScore: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default=text("0")
    )
    page: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    paragraph: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )

    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="reviews")
