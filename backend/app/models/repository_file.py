from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.code_chunk import CodeChunk
    from backend.app.models.repository import Repository


def utcnow() -> datetime:
    return datetime.now(UTC)


class RepositoryFile(Base):
    """One indexed file at one commit; content_hash drives incremental
    re-indexing (unchanged files keep their embeddings)."""

    __tablename__ = "repository_files"
    __table_args__ = (
        UniqueConstraint("repository_id", "commit_sha", "file_path", name="uq_file_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True)
    commit_sha: Mapped[str] = mapped_column(String(64))
    file_path: Mapped[str] = mapped_column(String(1024), index=True)
    language: Mapped[str] = mapped_column(String(32), default="python")
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    repository: Mapped["Repository"] = relationship(back_populates="files")
    chunks: Mapped[list["CodeChunk"]] = relationship(back_populates="repository_file")
