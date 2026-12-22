"""Repository indexing service.

Runs the ingestion pipeline and persists files/chunks/embeddings to
PostgreSQL + pgvector. Incremental: files whose content hash is unchanged
reuse their previous embeddings instead of being re-embedded.
"""

from __future__ import annotations

import logging

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.ingestion.embeddings import EmbeddingProvider
from backend.app.ingestion.github_loader import GitHubLoader, RepoFile
from backend.app.ingestion.pipeline import build_bundles
from backend.app.models.code_chunk import CodeChunk
from backend.app.models.repository import IndexingStatus, Repository
from backend.app.models.repository_file import RepositoryFile

logger = logging.getLogger(__name__)


def _existing_embeddings(
    session: Session, repository_id: int
) -> dict[str, list[list[float]]]:
    """content_hash -> chunk embeddings, for incremental reuse."""
    stmt = (
        select(RepositoryFile.content_hash, CodeChunk.embedding)
        .join(CodeChunk, CodeChunk.repository_file_id == RepositoryFile.id)
        .where(RepositoryFile.repository_id == repository_id)
        .order_by(RepositoryFile.id, CodeChunk.id)
    )
    grouped: dict[str, list[list[float]]] = {}
    for digest, embedding in session.execute(stmt):
        if embedding is not None:
            grouped.setdefault(digest, []).append(list(embedding))
    return grouped


def index_repository(
    session: Session,
    repository: Repository,
    provider: EmbeddingProvider | None = None,
    loader: GitHubLoader | None = None,
    files: list[RepoFile] | None = None,
) -> int:
    """Index one repository. Returns the number of chunks stored.

    `files` may be passed directly (local demo mode); otherwise they are
    loaded from GitHub."""
    loader = loader or GitHubLoader()
    repository.indexing_status = IndexingStatus.indexing.value
    session.flush()

    try:
        if files is None:
            files = loader.load_repo(repository.full_name, repository.default_branch)
            head_sha = _head_sha(loader, repository)
        else:
            head_sha = "local-demo"
        reuse = _existing_embeddings(session, repository.id)
        bundles = build_bundles(files, provider=provider, reuse_hashes=reuse)

        # Full refresh of the repo's indexed rows (reuse only copies vectors).
        file_ids = session.execute(
            select(RepositoryFile.id).where(
                RepositoryFile.repository_id == repository.id
            )
        ).scalars()
        file_ids = list(file_ids)
        if file_ids:
            session.execute(
                delete(CodeChunk).where(CodeChunk.repository_file_id.in_(file_ids))
            )
            session.execute(
                delete(RepositoryFile).where(RepositoryFile.id.in_(file_ids))
            )

        model_name = get_settings().embedding_model
        total_chunks = 0
        for bundle in bundles:
            repo_file = RepositoryFile(
                repository_id=repository.id,
                commit_sha=head_sha,
                file_path=bundle.file_path,
                language=bundle.language,
                content_hash=bundle.content_hash,
            )
            session.add(repo_file)
            session.flush()
            for chunk, embedding in zip(bundle.chunks, bundle.embeddings, strict=True):
                session.add(
                    CodeChunk(
                        repository_file_id=repo_file.id,
                        symbol_name=chunk.symbol_name,
                        symbol_type=chunk.symbol_type,
                        start_line=chunk.start_line,
                        end_line=chunk.end_line,
                        content=chunk.content,
                        embedding=embedding,
                        embedding_model=model_name,
                    )
                )
            total_chunks += len(bundle.chunks)

        repository.indexing_status = IndexingStatus.indexed.value
        repository.last_indexed_sha = head_sha
        session.flush()
        logger.info("Indexed %s: %d chunks", repository.full_name, total_chunks)
        return total_chunks
    except Exception:
        repository.indexing_status = IndexingStatus.failed.value
        session.flush()
        raise


def _head_sha(loader: GitHubLoader, repository: Repository) -> str:
    try:
        resp = loader._client.get(
            f"/repos/{repository.full_name}/commits/{repository.default_branch}"
        )
        resp.raise_for_status()
        return resp.json()["sha"]
    except Exception:
        return repository.default_branch
