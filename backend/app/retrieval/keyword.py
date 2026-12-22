"""Keyword retrieval using PostgreSQL full-text search."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.code_chunk import CodeChunk
from backend.app.models.repository_file import RepositoryFile


def keyword_search(
    session: Session,
    repository_id: int,
    query: str,
    top_k: int = 8,
) -> list[tuple[CodeChunk, RepositoryFile, float]]:
    """tsvector/tsquery full-text search over chunk content + symbol names."""
    tsquery = func.plainto_tsquery("english", query)
    tsvector = func.to_tsvector(
        "english", CodeChunk.symbol_name + " " + CodeChunk.content
    )
    rank = func.ts_rank(tsvector, tsquery)
    stmt = (
        select(CodeChunk, RepositoryFile, rank.label("rank"))
        .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
        .where(RepositoryFile.repository_id == repository_id)
        .where(tsvector.op("@@")(tsquery))
        .order_by(rank.desc())
        .limit(top_k)
    )
    return [
        (chunk, file, float(rank_value))
        for chunk, file, rank_value in session.execute(stmt)
    ]
