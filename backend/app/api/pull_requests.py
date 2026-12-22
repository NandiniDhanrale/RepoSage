from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.agent_run import AgentRun
from backend.app.models.approval import PullRequest
from backend.app.schemas.agent_run import PullRequestOut

router = APIRouter(tags=["pull-requests"])


@router.get("/pull-requests", response_model=list[PullRequestOut])
def list_pull_requests(db: Session = Depends(get_db)):
    stmt = select(PullRequest).order_by(PullRequest.created_at.desc()).limit(100)
    return list(db.execute(stmt).scalars())


@router.post("/agent-runs/{run_id}/pull-request", status_code=409)
def create_pull_request(run_id: int, db: Session = Depends(get_db)):
    """PR creation is never manual: it happens inside POST
    /agent-runs/{id}/approve after artifact-hash verification. This endpoint
    exists to make that policy explicit to API consumers."""
    run = db.get(AgentRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")
    raise HTTPException(
        status_code=409,
        detail="Draft PRs are created by approving a run at POST "
        "/agent-runs/{id}/approve — direct creation is not allowed.",
    )
