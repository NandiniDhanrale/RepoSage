"""Background tasks: agent runs and repository (re-)indexing."""

from __future__ import annotations

import logging

from backend.app.core.database import session_scope
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository
from backend.app.services.agent_service import run_workflow
from backend.app.services.ingestion_service import index_repository
from backend.app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=2)
def process_issue_task(self, issue_id: int) -> dict:
    """Run the autonomous agent workflow for one issue."""
    with session_scope() as session:
        issue = session.get(Issue, issue_id)
        if issue is None:
            return {"status": "error", "detail": f"issue {issue_id} not found"}
        repository = session.get(Repository, issue.repository_id)
        try:
            run = run_workflow(session, issue, repository)
        except Exception as exc:
            logger.exception("process_issue_task failed for issue %s", issue_id)
            raise self.retry(exc=exc, countdown=30) from exc
        return {"status": run.status, "run_id": run.id}


@celery_app.task(bind=True, max_retries=1)
def ingest_repository_task(self, repository_id: int) -> dict:
    """(Re-)index a repository: parse, chunk, embed, store in pgvector."""
    with session_scope() as session:
        repository = session.get(Repository, repository_id)
        if repository is None:
            return {"status": "error", "detail": f"repository {repository_id} not found"}
        try:
            chunks = index_repository(session, repository)
        except Exception as exc:
            logger.exception("ingest_repository_task failed for repo %s", repository_id)
            raise self.retry(exc=exc, countdown=60) from exc
        return {"status": repository.indexing_status, "chunks": chunks}
