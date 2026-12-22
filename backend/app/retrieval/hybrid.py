"""Hybrid retrieval: Reciprocal Rank Fusion over semantic + keyword lists."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.ingestion.embeddings import EmbeddingProvider, get_embedding_provider
from backend.app.retrieval.keyword import keyword_search
from backend.app.retrieval.semantic import semantic_search
from backend.app.schemas.search import SearchResult

RRF_K = 60  # standard constant; higher values flatten rank influence


def reciprocal_rank_fusion(
    *ranked_lists: list[tuple],
    top_k: int = 8,
) -> list[tuple]:
    """Fuse ranked (chunk, file, score) lists by chunk id."""
    rrf: dict[int, float] = {}
    entries: dict[int, tuple] = {}
    for ranked in ranked_lists:
        for rank, entry in enumerate(ranked):
            chunk = entry[0]
            rrf[chunk.id] = rrf.get(chunk.id, 0.0) + 1.0 / (RRF_K + rank + 1)
            entries[chunk.id] = entry
    ordered = sorted(rrf.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    return [(entries[chunk_id][0], entries[chunk_id][1], score) for chunk_id, score in ordered]


def hybrid_search(
    session: Session,
    repository_id: int,
    query: str,
    method: str = "hybrid",
    top_k: int | None = None,
    provider: EmbeddingProvider | None = None,
    repo_full_name: str = "",
) -> list[SearchResult]:
    settings = get_settings()
    top_k = top_k or settings.retrieval_top_k

    semantic: list[tuple] = []
    keyword: list[tuple] = []
    if method in {"semantic", "hybrid"}:
        provider = provider or get_embedding_provider()
        embedding = provider.embed([query])[0]
        semantic = semantic_search(session, repository_id, embedding, top_k)
    if method in {"keyword", "hybrid"}:
        keyword = keyword_search(session, repository_id, query, top_k)

    if method == "semantic":
        fused = semantic
    elif method == "keyword":
        fused = keyword
    else:
        fused = reciprocal_rank_fusion(semantic, keyword, top_k=top_k)

    return [
        SearchResult(
            file_path=file.file_path,
            symbol_name=chunk.symbol_name,
            symbol_type=chunk.symbol_type,
            start_line=chunk.start_line,
            end_line=chunk.end_line,
            content=chunk.content,
            score=round(float(score), 6),
            source_url=(
                f"https://github.com/{repo_full_name}/blob/{file.commit_sha}/"
                f"{file.file_path}#L{chunk.start_line}"
                if repo_full_name
                else ""
            ),
        )
        for chunk, file, score in fused
    ]
