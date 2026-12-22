"""GitHub REST integration: issue reads, branch/commit writes, draft PRs.

Uses least-privilege scopes: contents:write, pull_requests:write,
issues:read. All write operations are only ever triggered after explicit
human approval.
"""

from __future__ import annotations

import base64

import httpx

from backend.app.core.config import get_settings


class GitHubService:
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

    def get_file(self, full_name: str, path: str, ref: str) -> str:
        resp = self._client.get(f"/repos/{full_name}/contents/{path}", params={"ref": ref})
        resp.raise_for_status()
        return base64.b64decode(resp.json()["content"]).decode("utf-8", errors="replace")

    def get_default_branch_sha(self, full_name: str, branch: str) -> str:
        resp = self._client.get(f"/repos/{full_name}/git/ref/heads/{branch}")
        resp.raise_for_status()
        return resp.json()["object"]["sha"]

    def create_branch(self, full_name: str, branch: str, from_sha: str) -> None:
        resp = self._client.post(
            f"/repos/{full_name}/git/refs",
            json={"ref": f"refs/heads/{branch}", "sha": from_sha},
        )
        if resp.status_code == 422:  # branch already exists — reuse it
            return
        resp.raise_for_status()

    def commit_files(
        self,
        full_name: str,
        branch: str,
        files: dict[str, str],
        message: str,
        base_sha: str,
    ) -> str:
        """Commit whole-file contents to a branch via the git data API."""
        client = self._client

        base_commit = client.get(f"/repos/{full_name}/git/commits/{base_sha}")
        base_commit.raise_for_status()
        base_tree_sha = base_commit.json()["tree"]["sha"]

        tree_items = []
        for path, content in files.items():
            blob = client.post(
                f"/repos/{full_name}/git/blobs",
                json={"content": content, "encoding": "utf-8"},
            )
            blob.raise_for_status()
            tree_items.append(
                {
                    "path": path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": blob.json()["sha"],
                }
            )

        tree = client.post(
            f"/repos/{full_name}/git/trees",
            json={"base_tree": base_tree_sha, "tree": tree_items},
        )
        tree.raise_for_status()

        commit = client.post(
            f"/repos/{full_name}/git/commits",
            json={
                "message": message,
                "tree": tree.json()["sha"],
                "parents": [base_sha],
            },
        )
        commit.raise_for_status()
        commit_sha = commit.json()["sha"]

        ref = client.patch(
            f"/repos/{full_name}/git/refs/heads/{branch}", json={"sha": commit_sha}
        )
        ref.raise_for_status()
        return commit_sha

    def create_draft_pr(
        self,
        full_name: str,
        branch: str,
        base_branch: str,
        title: str,
        body: str,
    ) -> str:
        resp = self._client.post(
            f"/repos/{full_name}/pulls",
            json={
                "title": title,
                "head": branch,
                "base": base_branch,
                "body": body,
                "draft": True,
            },
        )
        resp.raise_for_status()
        return resp.json()["html_url"]
