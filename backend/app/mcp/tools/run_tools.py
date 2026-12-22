"""MCP tools exposing agent-run state for observability."""

from __future__ import annotations

from sqlalchemy import select

from backend.app.core.database import session_scope
from backend.app.models.agent_run import AgentRun, AgentRunStatus


def get_run_trace(run_id: int) -> dict:
    """Return the full execution trace for one agent run."""
    with session_scope() as session:
        run = session.get(AgentRun, run_id)
        if run is None:
            return {"error": f"agent run not found: {run_id}"}
        return {
            "run_id": run.id,
            "status": run.status,
            "current_step": run.current_step,
            "trace": run.trace,
            "tokens_used": run.tokens_used,
            "latency_seconds": run.latency_seconds,
        }


def list_pending_approvals() -> list[dict]:
    """List agent runs currently waiting for human approval."""
    with session_scope() as session:
        stmt = select(AgentRun).where(
            AgentRun.status == AgentRunStatus.review_required.value
        )
        return [
            {
                "run_id": run.id,
                "issue_id": run.issue_id,
                "current_step": run.current_step,
                "created_at": run.created_at.isoformat(),
            }
            for run in session.execute(stmt).scalars()
        ]
