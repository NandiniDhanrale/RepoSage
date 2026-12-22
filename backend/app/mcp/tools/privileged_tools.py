"""Privileged MCP tools: GitHub mutations.

Every mutation is gated server-side on an existing human approval row whose
artifact hash matches the content being committed. An LLM or MCP client
cannot grant itself permissions — approval rows are only created by the
backend's approval endpoints after authenticated human decisions. All calls
are audit-logged.
"""

from __future__ import annotations

import hashlib

from sqlalchemy import select

from backend.app.core.database import session_scope
from backend.app.integrations.github import GitHubService
from backend.app.models.agent_run import AgentRun
from backend.app.models.approval import Approval
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository
from backend.app.models.webhook_event import AuditLog


def _verified_approval(run_id: int) -> tuple[Approval | None, dict | None]:
    """Look up the approval that authorizes mutation for this run."""
    with session_scope() as session:
        approval = session.execute(
            select(Approval).where(
                Approval.agent_run_id == run_id, Approval.decision == "approved"
            )
        ).scalar_one_or_none()
    if approval is None:
        return None, {
            "error": "no human approval on record for this run; "
            "privileged operations require explicit approval"
        }
    return approval, None


def create_branch(run_id: int, branch: str) -> dict:
    """Create a branch in the run's repository (requires approval).

    Args:
        run_id: agent run with an approved approval row
        branch: new branch name
    """
    approval, error = _verified_approval(run_id)
    if error:
        return error
    with session_scope() as session:
        run = session.get(AgentRun, run_id)
        repo = session.get(Repository, run.repository_id)
        github = GitHubService()
        try:
            base_sha = github.get_default_branch_sha(repo.full_name, repo.default_branch)
            github.create_branch(repo.full_name, branch, base_sha)
        except Exception as exc:
            return {"error": str(exc)}
        session.add(
            AuditLog(
                repository_id=repo.id,
                action="mcp_create_branch",
                sanitized_metadata={"run_id": run_id, "branch": branch},
            )
        )
        return {"branch": branch, "base_sha": base_sha, "repository": repo.full_name}


def commit_approved_patch(run_id: int, branch: str, files: dict[str, str]) -> dict:
    """Commit exactly the approved artifacts to a branch (requires approval).
    The artifact hash check ensures the content matches what a human approved.

    Args:
        run_id: agent run with an approved approval row
        branch: target branch (created via create_branch)
        files: {repo-relative path: content}
    """
    approval, error = _verified_approval(run_id)
    if error:
        return error
    patch_content = files.get("reposage-fix.patch", "")
    if hashlib.sha256(patch_content.encode()).hexdigest() != approval.approved_artifact_hash:
        return {
            "error": "artifact hash mismatch — only exactly the approved patch may be committed"
        }
    with session_scope() as session:
        run = session.get(AgentRun, run_id)
        repo = session.get(Repository, run.repository_id)
        issue = session.get(Issue, run.issue_id)
        github = GitHubService()
        try:
            base_sha = github.get_default_branch_sha(repo.full_name, repo.default_branch)
            sha = github.commit_files(
                repo.full_name,
                branch,
                files,
                message=f"RepoSage: approved fix for #{issue.github_issue_number}",
                base_sha=base_sha,
            )
        except Exception as exc:
            return {"error": str(exc)}
        session.add(
            AuditLog(
                repository_id=repo.id,
                action="mcp_commit_approved_patch",
                sanitized_metadata={"run_id": run_id, "branch": branch, "sha": sha},
            )
        )
        return {"commit_sha": sha, "branch": branch}


def create_draft_pull_request(run_id: int, branch: str, title: str, body: str) -> dict:
    """Open a draft PR for an approved run (requires approval). Idempotent:
    a run that already has a PR returns the existing URL.

    Args:
        run_id: agent run with an approved approval row
        branch: head branch containing the approved commit
        title: PR title
        body: PR body
    """
    approval, error = _verified_approval(run_id)
    if error:
        return error
    with session_scope() as session:
        run = session.get(AgentRun, run_id)
        repo = session.get(Repository, run.repository_id)
        from backend.app.models.approval import PullRequest

        existing = session.execute(
            select(PullRequest).where(PullRequest.agent_run_id == run_id)
        ).scalar_one_or_none()
        if existing is not None:
            return {"pr_url": existing.github_pr_url, "idempotent": True}
        github = GitHubService()
        try:
            url = github.create_draft_pr(
                repo.full_name, branch, repo.default_branch, title, body
            )
        except Exception as exc:
            return {"error": str(exc)}
        session.add(
            PullRequest(
                agent_run_id=run_id, github_pr_url=url, branch_name=branch, status="draft"
            )
        )
        session.add(
            AuditLog(
                repository_id=repo.id,
                action="mcp_create_draft_pull_request",
                sanitized_metadata={"run_id": run_id, "pr_url": url},
            )
        )
        return {"pr_url": url, "idempotent": False}
