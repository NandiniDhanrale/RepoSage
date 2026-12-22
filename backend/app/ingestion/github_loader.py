"""Repository ingestion and file filtering.

Loads repository files either from a local checkout or through the GitHub
REST API, applying the project filters: Python files only (initial scope),
size caps, and exclusion of vendored/generated directories.
"""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass

import httpx

from backend.app.core.config import get_settings

ALLOWED_EXTENSIONS = {".py"}
EXCLUDED_DIRS = {
    ".git",
    ".github",
    "__pycache__",
    "node_modules",
    "venv",
    ".venv",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
}
# Never indexed: secrets and sensitive configuration (brief section 13).
EXCLUDED_FILES = {
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "secrets.yaml",
    "secrets.yml",
    "id_rsa",
}
EXCLUDED_EXTENSIONS = {".pem", ".key", ".p12", ".pfx", ".keystore"}
MAX_FILE_BYTES = 200_000


@dataclass
class RepoFile:
    path: str
    content: str


def should_include(path: str, size_bytes: int = 0) -> bool:
    normalized = path.replace("\\", "/")
    parts = set(normalized.split("/"))
    if parts & EXCLUDED_DIRS:
        return False
    basename = normalized.rsplit("/", 1)[-1]
    if basename in EXCLUDED_FILES:
        return False
    ext = os.path.splitext(path)[1]
    if ext in EXCLUDED_EXTENSIONS:
        return False
    if ext not in ALLOWED_EXTENSIONS:
        return False
    if size_bytes and size_bytes > MAX_FILE_BYTES:
        return False
    return True


def load_local_repo(root: str) -> list[RepoFile]:
    """Load filtered files from a local checkout (used by tests and dev)."""
    files: list[RepoFile] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for filename in filenames:
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, root)
            if not should_include(rel, os.path.getsize(full)):
                continue
            with open(full, encoding="utf-8", errors="replace") as fh:
                files.append(RepoFile(path=rel, content=fh.read()))
    return files


class GitHubLoader:
    """Fetch repository files through the GitHub REST API."""

    def __init__(self, token: str | None = None) -> None:
        settings = get_settings()
        self.token = token or settings.github_token
        self._client = httpx.Client(
            base_url="https://api.github.com",
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            },
            timeout=30.0,
        )

    def list_python_files(self, full_name: str, ref: str = "HEAD") -> list[dict]:
        """Return tree entries for files passing the ingestion filter."""
        resp = self._client.get(
            f"/repos/{full_name}/git/trees/{ref}", params={"recursive": "1"}
        )
        resp.raise_for_status()
        return [
            item
            for item in resp.json().get("tree", [])
            if item.get("type") == "blob"
            and should_include(item["path"], item.get("size", 0))
        ]

    def fetch_file(self, full_name: str, path: str, ref: str = "HEAD") -> RepoFile:
        resp = self._client.get(
            f"/repos/{full_name}/contents/{path}", params={"ref": ref}
        )
        resp.raise_for_status()
        data = resp.json()
        content = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        return RepoFile(path=path, content=content)

    def load_repo(self, full_name: str, ref: str = "HEAD") -> list[RepoFile]:
        return [
            self.fetch_file(full_name, item["path"], ref)
            for item in self.list_python_files(full_name, ref)
        ]
