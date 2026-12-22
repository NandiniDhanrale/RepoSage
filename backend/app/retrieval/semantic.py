"""Vector retrieval over pgvector, always scoped to one repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.code_chunk import CodeChunk
from backend.app.models.repository_file import RepositoryFile


def semantic_search(
    session: Session,
    repository_id: int,
    embedding: list[float],
    top_k: int = 8,
) -> list[tuple[CodeChunk, RepositoryFile, float]]:
    """Return (chunk, file, cosine_similarity) ranked nearest-first."""
    distance = CodeChunk.embedding.cosine_distance(embedding)
    stmt = (
        select(CodeChunk, RepositoryFile, distance.label("distance"))
        .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
        .where(RepositoryFile.repository_id == repository_id)
        .where(CodeChunk.embedding.is_not(None))
        .order_by(distance)
        .limit(top_k)
    )
    return [
        (chunk, file, 1.0 - float(dist))
        for chunk, file, dist in session.execute(stmt)
    ]
