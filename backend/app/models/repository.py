import enum
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.issue import Issue
    from backend.app.models.repository_file import RepositoryFile


def utcnow() -> datetime:
    return datetime.now(UTC)


class IndexingStatus(enum.StrEnum):
    pending = "pending"
    indexing = "indexing"
    indexed = "indexed"
    failed = "failed"


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(primary_key=True)
    installation_id: Mapped[int | None] = mapped_column(
        ForeignKey("github_installations.id"), nullable=True
    )
    github_repository_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    owner: Mapped[str] = mapped_column(String(255), index=True)
    name: Mapped[str] = mapped_column(String(255))
    default_branch: Mapped[str] = mapped_column(String(255), default="main")
    last_indexed_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    indexing_status: Mapped[str] = mapped_column(
        String(32), default=IndexingStatus.pending.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    files: Mapped[list["RepositoryFile"]] = relationship(back_populates="repository")
    issues: Mapped[list["Issue"]] = relationship(back_populates="repository")

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


class RepositoryMembership(Base):
    """Repository-level authorization: which user may access which repo."""

    __tablename__ = "repository_memberships"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(32), default="maintainer")  # viewer|maintainer
