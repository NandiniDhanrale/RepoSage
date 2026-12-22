from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.agent_run import AgentRun
from backend.app.models.approval import PullRequest
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "reposage-backend"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict:
    """Readiness: verifies the database is reachable."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail="database unreachable") from None
    return {"status": "ready"}


@router.get("/metrics")
def metrics(db: Session = Depends(get_db)) -> dict:
    """Operational counters derived from real rows — never fabricated."""
    def count(model) -> int:
        return db.execute(select(func.count(model.id))).scalar_one()

    statuses = dict(
        db.execute(select(AgentRun.status, func.count()).group_by(AgentRun.status)).all()
    )
    tokens = db.execute(select(func.coalesce(func.sum(AgentRun.token_usage), 0))).scalar_one()
    cost = db.execute(
        select(func.coalesce(func.sum(AgentRun.estimated_cost_usd), 0.0))
    ).scalar_one()
    return {
        "repositories": count(Repository),
        "issues": count(Issue),
        "agent_runs": count(AgentRun),
        "agent_runs_by_status": statuses,
        "pull_requests": count(PullRequest),
        "total_tokens_used": tokens,
        "total_estimated_cost_usd": round(float(cost), 6),
    }
