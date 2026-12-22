"""Read-only MCP tools over GitHub issues."""

from __future__ import annotations

from sqlalchemy import select

from backend.app.core.database import session_scope
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository


def _repo(session, repository: str):
    return session.execute(
        select(Repository).where(
            Repository.owner == repository.partition("/")[0],
            Repository.name == repository.partition("/")[2],
        )
    ).scalar_one_or_none()


def fetch_github_issue(repository: str, issue_number: int) -> dict:
    """Fetch one synchronized issue.

    Args:
        repository: full name, e.g. "owner/repo"
        issue_number: GitHub issue number
    """
    with session_scope() as session:
        repo = _repo(session, repository)
        if repo is None:
            return {"error": f"repository not connected: {repository}"}
        issue = session.execute(
            select(Issue).where(
                Issue.repository_id == repo.id,
                Issue.github_issue_number == issue_number,
            )
        ).scalar_one_or_none()
        if issue is None:
            return {"error": f"issue #{issue_number} not synchronized"}
        return {
            "number": issue.github_issue_number,
            "title": issue.title,
            "description": issue.description,
            "category": issue.category,
            "priority": issue.priority,
            "status": issue.status,
            "url": issue.url,
        }


def search_github_issues(repository: str, query: str, limit: int = 10) -> list[dict]:
    """Keyword search over synchronized issue titles/descriptions.

    Args:
        repository: full name, e.g. "owner/repo"
        query: substring to match (case-insensitive)
        limit: max results
    """
    with session_scope() as session:
        repo = _repo(session, repository)
        if repo is None:
            return [{"error": f"repository not connected: {repository}"}]
        pattern = f"%{query.lower()}%"
        stmt = (
            select(Issue)
            .where(
                Issue.repository_id == repo.id,
                Issue.title.ilike(pattern) | Issue.description.ilike(pattern),
            )
            .order_by(Issue.created_at.desc())
            .limit(limit)
        )
        return [
            {
                "number": i.github_issue_number,
                "title": i.title,
                "category": i.category,
                "status": i.status,
                "url": i.url,
            }
            for i in session.execute(stmt).scalars()
        ]


def search_similar_issues(repository: str, issue_text: str, top_k: int = 5) -> list[dict]:
    """Semantic similarity search over issues (duplicate discovery).

    Args:
        repository: full name, e.g. "owner/repo"
        issue_text: title/body text to compare against
        top_k: max results
    """
    from backend.app.ingestion.embeddings import get_embedding_provider

    provider = get_embedding_provider()
    embedding = provider.embed([issue_text])[0]
    distance = Issue.embedding.cosine_distance(embedding)
    with session_scope() as session:
        repo = _repo(session, repository)
        if repo is None:
            return [{"error": f"repository not connected: {repository}"}]
        stmt = (
            select(Issue, distance.label("distance"))
            .where(Issue.repository_id == repo.id, Issue.embedding.is_not(None))
            .order_by(distance)
            .limit(top_k)
        )
        return [
            {
                "number": i.github_issue_number,
                "title": i.title,
                "similarity": round(1.0 - float(dist), 4),
                "url": i.url,
            }
            for i, dist in session.execute(stmt)
        ]
