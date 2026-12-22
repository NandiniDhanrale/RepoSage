from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.agent_run import AgentRun
from backend.app.models.user import User
from backend.app.schemas.agent_run import AgentRunOut, ApprovalDecision, ReviewPackage
from backend.app.services.agent_service import (
    approve_run,
    build_review_package,
    reject_run,
)

router = APIRouter(prefix="/agent-runs", tags=["approvals"])


def _run_or_404(db: Session, run_id: int) -> AgentRun:
    run = db.get(AgentRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.get("/{run_id}/review", response_model=ReviewPackage)
def review(run_id: int, db: Session = Depends(get_db)):
    """Everything a human needs to decide: evidence, artifacts, risks."""
    return build_review_package(db, _run_or_404(db, run_id))


@router.post("/{run_id}/approve", response_model=AgentRunOut)
def approve(
    run_id: int,
    decision: ApprovalDecision,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    run = _run_or_404(db, run_id)
    try:
        return approve_run(db, run, user.id if user else None, decision.comments)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{run_id}/reject", response_model=AgentRunOut)
def reject(
    run_id: int,
    decision: ApprovalDecision,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    run = _run_or_404(db, run_id)
    try:
        return reject_run(db, run, user.id if user else None, decision.comments)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
