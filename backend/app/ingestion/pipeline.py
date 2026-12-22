"""End-to-end repository indexing pipeline.

load -> parse (tree-sitter) -> chunk (syntax-aware) -> embed -> pgvector.

Incremental indexing: files are keyed by content hash; unchanged files reuse
their previous embeddings instead of being re-embedded.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from backend.app.ingestion.chunker import CodeChunkData, chunk_file
from backend.app.ingestion.code_parser import parse_python_file
from backend.app.ingestion.embeddings import EmbeddingProvider, get_embedding_provider
from backend.app.ingestion.github_loader import RepoFile


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def language_for_path(path: str) -> str:
    ext = path.rsplit(".", 1)[-1] if "." in path else ""
    return {"py": "python"}.get(ext, ext or "unknown")


@dataclass
class FileIndexBundle:
    """Everything needed to persist one file and its chunks."""

    file_path: str
    language: str
    content_hash: str
    chunks: list[CodeChunkData] = field(default_factory=list)
    embeddings: list[list[float]] = field(default_factory=list)


def build_bundles(
    files: list[RepoFile],
    provider: EmbeddingProvider | None = None,
    reuse_hashes: dict[str, list[list[float]]] | None = None,
) -> list[FileIndexBundle]:
    """Parse + chunk + embed each file.

    reuse_hashes maps content_hash -> previously computed chunk embeddings;
    matching files are not re-embedded (incremental indexing).
    """
    provider = provider or get_embedding_provider()
    reuse_hashes = reuse_hashes or {}
    bundles: list[FileIndexBundle] = []

    for repo_file in files:
        digest = content_hash(repo_file.content)
        parsed = parse_python_file(repo_file.path, repo_file.content)
        chunks = chunk_file(parsed, repo_file.content)
        bundle = FileIndexBundle(
            file_path=repo_file.path,
            language=language_for_path(repo_file.path),
            content_hash=digest,
            chunks=chunks,
        )
        if digest in reuse_hashes and len(reuse_hashes[digest]) == len(chunks):
            bundle.embeddings = reuse_hashes[digest]
        elif chunks:
            bundle.embeddings = provider.embed([c.retrieval_text for c in chunks])
        bundles.append(bundle)
    return bundles
