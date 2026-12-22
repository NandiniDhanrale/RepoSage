"""GitHub webhook receiver.

Verifies X-Hub-Signature-256 (HMAC-SHA256), deduplicates delivery IDs
(replay protection), upserts the issue, embeds it for duplicate detection,
and enqueues an agent run. Heavy work runs in Celery so the webhook answers
well inside GitHub's 10-second timeout.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.auth.github import verify_webhook_signature
from backend.app.core.database import get_db
from backend.app.ingestion.embeddings import get_embedding_provider
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository
from backend.app.models.webhook_event import WebhookEvent
from backend.app.schemas.webhook import IssueEventPayload

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])


@router.post("/webhooks/github", status_code=202)
async def github_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
    x_github_event: str | None = Header(default=None),
    x_github_delivery: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    body = await request.body()
    if not verify_webhook_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    # Replay protection: deduplicate delivery IDs.
    if x_github_delivery:
        existing = db.execute(
            select(WebhookEvent).where(WebhookEvent.delivery_id == x_github_delivery)
        ).scalar_one_or_none()
        if existing is not None:
            return {"status": "duplicate_delivery", "delivery_id": x_github_delivery}
        db.add(
            WebhookEvent(delivery_id=x_github_delivery, event_type=x_github_event or "")
        )
        db.flush()

    if x_github_event != "issues":
        return {"status": "ignored", "event": x_github_event}

    payload = IssueEventPayload.model_validate(await request.json())
    if payload.action not in {"opened", "reopened", "edited"}:
        return {"status": "ignored", "action": payload.action}

    owner, _, name = payload.repository.full_name.partition("/")
    repo = db.execute(
        select(Repository).where(Repository.owner == owner, Repository.name == name)
    ).scalar_one_or_none()
    if repo is None:
        repo = Repository(
            owner=owner, name=name, default_branch=payload.repository.default_branch
        )
        db.add(repo)
        db.flush()

    issue = db.execute(
        select(Issue).where(
            Issue.repository_id == repo.id,
            Issue.github_issue_number == payload.issue.number,
        )
    ).scalar_one_or_none()
    if issue is None:
        issue = Issue(repository_id=repo.id, github_issue_number=payload.issue.number)
        db.add(issue)

    issue.title = payload.issue.title
    issue.description = payload.issue.body or ""
    issue.author = (payload.issue.user or {}).get("login", "")
    issue.status = payload.issue.state
    issue.labels = [label.get("name", "") for label in payload.issue.labels]
    issue.url = payload.issue.html_url
    db.flush()

    # Embed now so duplicate detection is a pure vector search later.
    try:
        provider = get_embedding_provider()
        issue.embedding = provider.embed([f"{issue.title}\n\n{issue.description}"])[0]
    except Exception as exc:  # embedding service down — still enqueue the run
        logger.warning("Issue embedding failed: %s", exc)

    if x_github_delivery:
        event = db.execute(
            select(WebhookEvent).where(WebhookEvent.delivery_id == x_github_delivery)
        ).scalar_one_or_none()
        if event is not None:
            event.processing_status = "processing"

    from backend.app.workers.tasks import process_issue_task

    process_issue_task.delay(issue.id)
    return {"status": "accepted", "issue_id": issue.id}
