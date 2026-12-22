"""Read-only MCP tools over indexed repositories.

Narrowly scoped, typed inputs/outputs, repository-scoped authorization:
every tool takes an explicit repository full name and only sees that repo.
"""

from __future__ import annotations

import re

from sqlalchemy import select

from backend.app.core.database import session_scope
from backend.app.ingestion.embeddings import get_embedding_provider
from backend.app.models.code_chunk import CodeChunk
from backend.app.models.repository import Repository
from backend.app.models.repository_file import RepositoryFile


def _repo_or_error(session, repository: str):
    repo = session.execute(
        select(Repository).where(
            Repository.owner == repository.partition("/")[0],
            Repository.name == repository.partition("/")[2],
        )
    ).scalar_one_or_none()
    if repo is None:
        return None, {"error": f"repository not connected: {repository}"}
    return repo, None


def get_repository_metadata(repository: str) -> dict:
    """Get basic metadata for a connected repository.

    Args:
        repository: full name, e.g. "owner/repo"
    """
    with session_scope() as session:
        repo, error = _repo_or_error(session, repository)
        if error:
            return error
        file_count = len(
            session.execute(
                select(RepositoryFile.id).where(RepositoryFile.repository_id == repo.id)
            ).all()
        )
        return {
            "full_name": repository,
            "default_branch": repo.default_branch,
            "indexing_status": repo.indexing_status,
            "last_indexed_sha": repo.last_indexed_sha,
            "files_indexed": file_count,
        }


def list_repository_files(repository: str) -> list[str]:
    """List every indexed file path in a repository.

    Args:
        repository: full name, e.g. "owner/repo"
    """
    with session_scope() as session:
        repo, error = _repo_or_error(session, repository)
        if error:
            return []
        stmt = (
            select(RepositoryFile.file_path)
            .where(RepositoryFile.repository_id == repo.id)
            .order_by(RepositoryFile.file_path)
        )
        return list(session.execute(stmt).scalars())


def read_repository_file(repository: str, path: str) -> dict:
    """Read an indexed file as ordered chunks.

    Args:
        repository: full name, e.g. "owner/repo"
        path: file path inside the repository
    """
    # Path traversal protection: normalize and forbid escapes.
    normalized = path.replace("\\", "/").lstrip("/")
    if ".." in normalized.split("/"):
        return {"error": "invalid path"}
    with session_scope() as session:
        repo, error = _repo_or_error(session, repository)
        if error:
            return error
        stmt = (
            select(CodeChunk, RepositoryFile)
            .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
            .where(
                RepositoryFile.repository_id == repo.id,
                RepositoryFile.file_path == normalized,
            )
            .order_by(CodeChunk.start_line)
        )
        rows = session.execute(stmt).all()
        if not rows:
            return {"error": f"file not indexed: {normalized}"}
        file = rows[0][1]
        return {
            "path": normalized,
            "language": file.language,
            "commit_sha": file.commit_sha,
            "chunks": [
                {
                    "symbol_name": c.symbol_name,
                    "symbol_type": c.symbol_type,
                    "start_line": c.start_line,
                    "end_line": c.end_line,
                    "content": c.content,
                }
                for c, _ in rows
            ],
        }


def get_commit_diff(repository: str, base: str, head: str) -> dict:
    """Fetch a commit diff from GitHub (read-only, network call).

    Args:
        repository: full name, e.g. "owner/repo"
        base: base commit SHA or branch
        head: head commit SHA or branch
    """
    from backend.app.integrations.github import GitHubService

    client = GitHubService()._client
    resp = client.get(f"/repos/{repository}/compare/{base}...{head}")
    if resp.status_code != 200:
        return {"error": f"compare failed ({resp.status_code})"}
    data = resp.json()
    return {
        "ahead_by": data.get("ahead_by"),
        "files": [
            {"filename": f["filename"], "status": f["status"], "patch": f.get("patch", "")}
            for f in data.get("files", [])
        ],
    }


def get_repository_dependencies(repository: str) -> dict:
    """Infer direct imports used across the indexed codebase."""
    with session_scope() as session:
        repo, error = _repo_or_error(session, repository)
        if error:
            return error
        stmt = (
            select(CodeChunk.content)
            .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
            .where(
                RepositoryFile.repository_id == repo.id,
                CodeChunk.symbol_type == "module",
            )
        )
        imports: set[str] = set()
        for (content,) in session.execute(stmt):
            for match in re.finditer(r"^(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", content, re.M):
                imports.add(match.group(1))
        return {"repository": repository, "top_level_imports": sorted(imports)}


def search_repository_code(repository: str, query: str, top_k: int = 8) -> list[dict]:
    """Semantic search over indexed code chunks.

    Args:
        repository: full name, e.g. "owner/repo"
        query: natural-language or identifier query
        top_k: max results
    """
    provider = get_embedding_provider()
    embedding = provider.embed([query])[0]
    distance = CodeChunk.embedding.cosine_distance(embedding)
    with session_scope() as session:
        repo, error = _repo_or_error(session, repository)
        if error:
            return [error]
        stmt = (
            select(CodeChunk, RepositoryFile, distance.label("distance"))
            .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
            .where(RepositoryFile.repository_id == repo.id)
            .where(CodeChunk.embedding.is_not(None))
            .order_by(distance)
            .limit(top_k)
        )
        return [
            {
                "file_path": file.file_path,
                "symbol_name": chunk.symbol_name,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "content": chunk.content,
                "similarity": round(1.0 - float(dist), 4),
            }
            for chunk, file, dist in session.execute(stmt)
        ]


def retrieve_code_context(repository: str, issue_text: str, top_k: int = 8) -> list[dict]:
    """Retrieve code context relevant to an issue description.

    Args:
        repository: full name, e.g. "owner/repo"
        issue_text: issue title and body text
        top_k: max results
    """
    return search_repository_code(repository, issue_text, top_k)


def get_existing_tests(repository: str) -> list[dict]:
    """List indexed test files with their test functions.

    Args:
        repository: full name, e.g. "owner/repo"
    """
    with session_scope() as session:
        repo, error = _repo_or_error(session, repository)
        if error:
            return [error]
        stmt = (
            select(CodeChunk, RepositoryFile)
            .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
            .where(
                RepositoryFile.repository_id == repo.id,
                RepositoryFile.file_path.like("%test%"),
                CodeChunk.symbol_type == "function",
            )
            .order_by(RepositoryFile.file_path)
        )
        return [
            {
                "file_path": file.file_path,
                "test_function": chunk.symbol_name,
                "start_line": chunk.start_line,
            }
            for chunk, file in session.execute(stmt)
        ]
