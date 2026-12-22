import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from backend.app.core.database import get_db
from backend.app.models.agent_run import AgentRun, AgentRunStatus
from backend.app.models.issue import Issue
from backend.app.schemas.agent_run import (
    AgentRunDetail,
    AgentRunOut,
    AgentRunSummary,
    AgentStepOut,
    ArtifactOut,
)

router = APIRouter(prefix="/agent-runs", tags=["agent-runs"])


def _get_run(db: Session, run_id: int) -> AgentRun:
    run = db.get(AgentRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.get("", response_model=list[AgentRunSummary])
def list_agent_runs(limit: int = 50, db: Session = Depends(get_db)):
    stmt = (
        select(AgentRun, Issue)
        .join(Issue, AgentRun.issue_id == Issue.id)
        .order_by(AgentRun.created_at.desc())
        .limit(limit)
    )
    return [
        AgentRunSummary(
            id=run.id,
            issue_id=run.issue_id,
            issue_title=issue.title,
            issue_number=issue.github_issue_number,
            status=run.status,
            current_step=run.current_step,
            created_at=run.created_at,
        )
        for run, issue in db.execute(stmt)
    ]


@router.get("/{run_id}", response_model=AgentRunDetail)
def get_agent_run(run_id: int, db: Session = Depends(get_db)):
    run = _get_run(db, run_id)
    return AgentRunDetail(
        **AgentRunOut.model_validate(run).model_dump(),
        steps=[AgentStepOut.model_validate(s) for s in run.steps],
        artifacts=[ArtifactOut.model_validate(a) for a in run.artifacts],
    )


@router.get("/{run_id}/steps", response_model=list[AgentStepOut])
def get_agent_run_steps(run_id: int, db: Session = Depends(get_db)):
    run = _get_run(db, run_id)
    return [AgentStepOut.model_validate(s) for s in run.steps]


@router.post("/{run_id}/cancel", response_model=AgentRunOut)
def cancel_agent_run(run_id: int, db: Session = Depends(get_db)):
    run = _get_run(db, run_id)
    if run.status not in {AgentRunStatus.queued.value, AgentRunStatus.running.value}:
        raise HTTPException(
            status_code=409, detail=f"Run cannot be cancelled (status={run.status})"
        )
    run.status = AgentRunStatus.cancelled.value
    db.flush()
    return run


@router.post("/{run_id}/retry", status_code=202)
def retry_agent_run(run_id: int, db: Session = Depends(get_db)):
    """Re-enqueue the underlying issue for a fresh workflow run."""
    run = _get_run(db, run_id)
    if run.status not in {AgentRunStatus.failed.value, AgentRunStatus.cancelled.value}:
        raise HTTPException(
            status_code=409, detail=f"Run cannot be retried (status={run.status})"
        )
    from backend.app.workers.tasks import process_issue_task

    process_issue_task.delay(run.issue_id)
    return {"status": "queued", "issue_id": run.issue_id}


@router.get("/{run_id}/events")
async def stream_run_events(run_id: int, db: Session = Depends(get_db)):
    """Server-Sent Events stream of the run's step updates."""
    run = _get_run(db, run_id)

    async def events():
        sent = 0
        while True:
            db.refresh(run)
            steps = run.steps or []
            for step in steps[sent:]:
                yield {
                    "event": "step",
                    "data": json.dumps(
                        AgentStepOut.model_validate(step).model_dump(mode="json")
                    ),
                }
            sent = len(steps)
            if run.status in {
                "completed", "failed", "rejected", "cancelled", "ended",
                "review_required",
            }:
                yield {"event": "done", "data": json.dumps({"status": run.status})}
                return
            await asyncio.sleep(2)

    return EventSourceResponse(events())
