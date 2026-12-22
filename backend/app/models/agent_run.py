import enum
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.issue import Issue


def utcnow() -> datetime:
    return datetime.now(UTC)


class AgentRunStatus(enum.StrEnum):
    queued = "queued"
    running = "running"
    review_required = "review_required"  # awaiting human approval
    completed = "completed"  # draft PR created
    ended = "ended"  # workflow ended without a PR (duplicate/clarification)
    failed = "failed"
    cancelled = "cancelled"
    rejected = "rejected"


class AgentRun(Base):
    """Authoritative workflow state, persisted in PostgreSQL."""

    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id"), index=True)
    workflow_version: Mapped[str] = mapped_column(String(32), default="v1")
    status: Mapped[str] = mapped_column(
        String(32), default=AgentRunStatus.queued.value, index=True
    )
    current_step: Mapped[str] = mapped_column(String(128), default="")
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    token_usage: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    issue: Mapped["Issue"] = relationship(back_populates="agent_runs")
    steps: Mapped[list["AgentStep"]] = relationship(
        back_populates="agent_run", order_by="AgentStep.id"
    )
    artifacts: Mapped[list["GeneratedArtifact"]] = relationship(back_populates="agent_run")


class AgentStep(Base):
    """One node execution within a run — the observable execution summary
    (never hidden chain-of-thought)."""

    __tablename__ = "agent_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_run_id: Mapped[int] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    node_name: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="completed")
    execution_duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    sanitized_output: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    error_message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    agent_run: Mapped["AgentRun"] = relationship(back_populates="steps")


class GeneratedArtifact(Base):
    """Content the workflow produced: regression tests, proposed patches."""

    __tablename__ = "generated_artifacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_run_id: Mapped[int] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    artifact_type: Mapped[str] = mapped_column(String(64))  # regression_test|patch
    artifact_content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    agent_run: Mapped["AgentRun"] = relationship(back_populates="artifacts")
