import enum
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.config import get_settings
from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.agent_run import AgentRun
    from backend.app.models.repository import Repository


def utcnow() -> datetime:
    return datetime.now(UTC)


class IssueCategory(enum.StrEnum):
    bug = "bug"
    feature_request = "feature_request"
    documentation = "documentation"
    performance = "performance"
    security = "security"
    question = "question"
    refactoring = "refactoring"
    testing = "testing"
    other = "other"
    unclassified = "unclassified"


class IssuePriority(enum.StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    unassigned = "unassigned"


class Issue(Base):
    __tablename__ = "issues"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True)
    github_issue_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(1024))
    description: Mapped[str] = mapped_column(Text, default="")
    author: Mapped[str] = mapped_column(String(255), default="")
    url: Mapped[str] = mapped_column(String(1024), default="")
    labels: Mapped[list] = mapped_column(JSON, default=list)
    category: Mapped[str] = mapped_column(
        String(32), default=IssueCategory.unclassified.value, index=True
    )
    priority: Mapped[str] = mapped_column(
        String(32), default=IssuePriority.unassigned.value
    )
    status: Mapped[str] = mapped_column(String(32), default="open")  # GitHub issue state

    # Embedding of title + description for duplicate detection.
    embedding = mapped_column(Vector(get_settings().embedding_dim), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    repository: Mapped["Repository"] = relationship(back_populates="issues")
    agent_runs: Mapped[list["AgentRun"]] = relationship(back_populates="issue")


class DuplicateCandidate(Base):
    """A suggested duplicate pair; never auto-closed, always human-reviewed."""

    __tablename__ = "duplicate_candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id"), index=True)
    candidate_issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id"))
    similarity_score: Mapped[float] = mapped_column(Float)
    detection_method: Mapped[str] = mapped_column(String(64), default="embedding")
    review_status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
