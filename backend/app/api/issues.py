from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.classifier import heuristic_classify
from backend.app.api.deps import get_authorized_repository
from backend.app.core.database import get_db
from backend.app.models.issue import DuplicateCandidate, Issue
from backend.app.models.repository import Repository
from backend.app.schemas.common import Page
from backend.app.schemas.issue import (
    ClassificationResult,
    DuplicateCandidateOut,
    IssueOut,
)

router = APIRouter(tags=["issues"])


@router.get("/repositories/{repo_id}/issues", response_model=Page[IssueOut])
def list_repository_issues(
    repo: Repository = Depends(get_authorized_repository),
    category: str | None = None,
    priority: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    stmt = select(Issue).where(Issue.repository_id == repo.id)
    if category:
        stmt = stmt.where(Issue.category == category)
    if priority:
        stmt = stmt.where(Issue.priority == priority)
    items = list(
        db.execute(
            stmt.order_by(Issue.created_at.desc()).limit(limit).offset(offset)
        ).scalars()
    )
    total = len(items)  # cheap for MVP volumes; switch to count() at scale
    return Page(
        items=[IssueOut.model_validate(i) for i in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/issues/{issue_id}", response_model=IssueOut)
def get_issue(issue_id: int, db: Session = Depends(get_db)):
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")
    return issue


@router.post("/issues/{issue_id}/classify", response_model=ClassificationResult)
def classify(issue_id: int, db: Session = Depends(get_db)):
    """On-demand (re-)classification. Never modifies GitHub labels."""
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")
    result = heuristic_classify(issue.title, issue.description, issue.labels)
    issue.category = result.category
    issue.priority = result.priority
    db.flush()
    return result


@router.get("/issues/{issue_id}/duplicates", response_model=list[DuplicateCandidateOut])
def duplicates(issue_id: int, db: Session = Depends(get_db)):
    if db.get(Issue, issue_id) is None:
        raise HTTPException(status_code=404, detail="Issue not found")
    stmt = (
        select(DuplicateCandidate)
        .where(DuplicateCandidate.issue_id == issue_id)
        .order_by(DuplicateCandidate.similarity_score.desc())
    )
    return list(db.execute(stmt).scalars())


@router.post("/issues/{issue_id}/analyze", status_code=202)
def analyze(issue_id: int, db: Session = Depends(get_db)):
    """Enqueue the full agent workflow for an issue."""
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")
    from backend.app.workers.tasks import process_issue_task

    process_issue_task.delay(issue.id)
    return {"status": "queued", "issue_id": issue.id}
