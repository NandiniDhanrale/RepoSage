"""Duplicate detection agent.

Embeds the incoming issue, runs pgvector cosine-similarity search over
historical issues of the same repository, and records suggestions in the
duplicate_candidates table. Issues are never auto-closed: duplicates only
end the workflow early with a suggestion for human review.
"""

from __future__ import annotations

from datetime import UTC

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.state import AgentState
from backend.app.core.config import get_settings
from backend.app.ingestion.embeddings import EmbeddingProvider, get_embedding_provider
from backend.app.models.issue import DuplicateCandidate, Issue


def embed_issue_text(title: str, body: str, provider: EmbeddingProvider) -> list[float]:
    return provider.embed([f"{title}\n\n{body}"])[0]


def find_duplicates(
    session: Session,
    repository_id: int,
    issue_id: int,
    embedding: list[float],
    threshold: float | None = None,
    limit: int = 5,
) -> list[dict]:
    threshold = threshold or get_settings().duplicate_threshold
    distance = Issue.embedding.cosine_distance(embedding)
    stmt = (
        select(Issue, distance.label("distance"))
        .where(
            Issue.repository_id == repository_id,
            Issue.id != issue_id,
            Issue.embedding.is_not(None),
        )
        .order_by(distance)
        .limit(limit)
    )
    results = []
    for issue, dist in session.execute(stmt):
        similarity = 1.0 - float(dist)
        if similarity >= threshold:
            results.append(
                {
                    "issue_id": issue.id,
                    "number": issue.github_issue_number,
                    "title": issue.title,
                    "url": issue.url,
                    "similarity": round(similarity, 4),
                }
            )
    return results


def detect_duplicates(
    state: AgentState,
    session: Session,
    provider: EmbeddingProvider | None = None,
) -> dict:
    """LangGraph node: semantic duplicate search, persisted as candidates."""
    provider = provider or get_embedding_provider()
    embedding = embed_issue_text(state["issue_title"], state.get("issue_body", ""), provider)
    duplicates = find_duplicates(
        session, state["repository_id"], state["issue_id"], embedding
    )

    for dup in duplicates:
        session.merge(
            DuplicateCandidate(
                issue_id=state["issue_id"],
                candidate_issue_id=dup["issue_id"],
                similarity_score=dup["similarity"],
                detection_method="embedding",
                review_status="pending",
            )
        )
    session.flush()

    is_duplicate = len(duplicates) > 0
    return {
        "duplicates": duplicates,
        "is_duplicate": is_duplicate,
        "issue_embedding": embedding,
        "trace": [
            *state.get("trace", []),
            {
                "step": "detect_duplicates",
                "summary": (
                    f"Duplicate search completed: {len(duplicates)} similar issue(s) "
                    "suggested for review"
                    if duplicates
                    else "Duplicate search completed: no duplicates found"
                ),
                "detail": {"duplicates": duplicates},
                "at": _now(),
            },
        ],
    }


def _now() -> str:
    from datetime import datetime

    return datetime.now(UTC).isoformat()
