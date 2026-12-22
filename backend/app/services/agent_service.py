"""Agent run orchestration and the human approval gate.

Owns the AgentRun lifecycle: execute the autonomous workflow phase, persist
steps/artifacts durably, stop at the approval gate, verify the approved
artifact hash on approval, then publish exactly the approved changes as a
GitHub draft PR — idempotently, never auto-merged.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.graph import (
    WORKFLOW_VERSION,
    WorkflowDeps,
    build_graph,
    create_draft_pr_node,
    initial_state,
    invoke_graph,
)
from backend.app.agents.llm import FakeLLM, LLMClient, LLMError
from backend.app.agents.state import AgentState
from backend.app.core.config import get_settings
from backend.app.ingestion.embeddings import EmbeddingProvider
from backend.app.integrations.github import GitHubService
from backend.app.models.agent_run import (
    AgentRun,
    AgentRunStatus,
    AgentStep,
    GeneratedArtifact,
)
from backend.app.models.approval import Approval, PullRequest
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository
from backend.app.models.webhook_event import AuditLog
from backend.app.schemas.agent_run import ReviewPackage
from sandbox.runner import SandboxRunner

logger = logging.getLogger(__name__)


def artifact_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _persist_state(session: Session, run: AgentRun, state: AgentState) -> None:
    """Write trace entries and artifacts from the final state into
    agent_steps / generated_artifacts (authoritative durable state)."""
    existing_steps = len(run.steps)
    for entry in state.get("trace", [])[existing_steps:]:
        session.add(
            AgentStep(
                agent_run_id=run.id,
                node_name=entry["step"],
                status="completed",
                sanitized_output=entry["summary"][:4000],
                detail=entry.get("detail", {}),
            )
        )
    if state.get("generated_tests"):
        session.add(
            GeneratedArtifact(
                agent_run_id=run.id,
                artifact_type="regression_test",
                artifact_content=state["generated_tests"],
                content_hash=artifact_hash(state["generated_tests"]),
            )
        )
    if state.get("proposed_patch"):
        session.add(
            GeneratedArtifact(
                agent_run_id=run.id,
                artifact_type="patch",
                artifact_content=state["proposed_patch"],
                content_hash=artifact_hash(state["proposed_patch"]),
            )
        )
    run.current_step = state["trace"][-1]["step"] if state.get("trace") else ""
    run.retry_count = state.get("retry_count", 0)
    run.token_usage = state.get("tokens_used", 0)
    run.estimated_cost_usd = state.get("estimated_cost_usd", 0.0)
    if state.get("error"):
        run.error = state["error"]


def make_draft_pr_creator(session: Session, github: GitHubService, run: AgentRun):
    """Build the phase-2 publisher with module-L verification baked in."""

    def create(state: AgentState) -> str:
        full_name = state["repo_full_name"]

        # 1. Verify the target repository/base commit is still valid.
        repository = session.get(Repository, state["repository_id"])
        base_sha = github.get_default_branch_sha(full_name, repository.default_branch)

        # 2. Verify the approved patch has not changed.
        approved = session.execute(
            select(Approval).where(
                Approval.agent_run_id == run.id, Approval.decision == "approved"
            )
        ).scalar_one_or_none()
        if approved is None:
            raise RuntimeError("no approval on record for this run")
        patch_hash = artifact_hash(state.get("proposed_patch", ""))
        if approved.approved_artifact_hash != patch_hash:
            raise RuntimeError(
                "approved artifact hash mismatch — the patch changed after approval"
            )

        # 3-4. Create a dedicated branch and commit only approved changes.
        branch = f"reposage/issue-{state['issue_number']}-run-{run.id}"
        github.create_branch(full_name, branch, base_sha)
        files: dict[str, str] = {}
        if state.get("generated_tests"):
            files[f"tests/test_issue_{state['issue_number']}_regression.py"] = state[
                "generated_tests"
            ]
        if state.get("proposed_patch"):
            files["reposage-fix.patch"] = state["proposed_patch"]
        github.commit_files(
            full_name,
            branch,
            files,
            message=(
                f"RepoSage: proposed fix for #{state['issue_number']} "
                f"({state['issue_title'][:60]})"
            ),
            base_sha=base_sha,
        )

        # 5-7. Create the draft PR linking the original issue.
        evidence = "\n".join(
            f"- {t['step']}: {t['summary']}" for t in state.get("trace", [])
        )
        body = (
            f"## RepoSage draft fix\n\n"
            f"Closes #{state['issue_number']} — {state['issue_title']}\n\n"
            f"### Agent execution summary\n{evidence}\n\n"
            f"### Validation\n"
            f"- sandbox passed: {state.get('sandbox_passed', False)}\n"
            f"- {state.get('validation_summary', 'validation unsupported')}\n\n"
            f"### Risks\n"
            + "\n".join(f"- {r}" for r in state.get("patch_risks", []) or ["none recorded"])
            + "\n\n_Generated by RepoSage after explicit human approval. "
            "Never auto-merged; review carefully before marking ready._"
        )
        return github.create_draft_pr(
            full_name,
            branch,
            base_branch=repository.default_branch,
            title=f"[RepoSage] Fix #{state['issue_number']}: {state['issue_title'][:70]}",
            body=body,
        )

    return create


def _build_deps(
    session: Session,
    run: AgentRun,
    repository: Repository,
    embedding_provider: EmbeddingProvider | None,
) -> WorkflowDeps:
    settings = get_settings()
    if settings.demo_mode:
        llm: LLMClient | FakeLLM | None = FakeLLM()
    else:
        llm = None
        try:
            candidate = LLMClient()
            if candidate.provider == "openrouter" and not candidate.api_key:
                candidate = None  # heuristic classifier still works
            llm = candidate
        except LLMError:
            llm = None

    github = GitHubService()
    sandbox_runner = SandboxRunner() if settings.sandbox_enabled else None
    file_provider = None
    if settings.sandbox_enabled and settings.github_token:

        def file_provider(full_name: str, paths: list[str]) -> dict[str, str]:
            return {
                p: github.get_file(full_name, p, repository.default_branch)
                for p in paths
            }

    return WorkflowDeps(
        session=session,
        llm=llm,
        embedding_provider=embedding_provider,
        sandbox_runner=sandbox_runner,
        file_provider=file_provider,
        draft_pr_creator=make_draft_pr_creator(session, github, run),
    )


def run_workflow(
    session: Session,
    issue: Issue,
    repository: Repository,
    embedding_provider: EmbeddingProvider | None = None,
) -> AgentRun:
    """Execute the autonomous phase for one issue, stopping at the gate."""
    run = AgentRun(
        repository_id=repository.id,
        issue_id=issue.id,
        workflow_version=WORKFLOW_VERSION,
        status=AgentRunStatus.running.value,
        started_at=datetime.now(UTC),
    )
    session.add(run)
    session.flush()

    deps = _build_deps(session, run, repository, embedding_provider)
    state = initial_state(
        run_id=run.id,
        repository_id=repository.id,
        issue_id=issue.id,
        repo_full_name=repository.full_name,
        issue_number=issue.github_issue_number,
        issue_title=issue.title,
        issue_body=issue.description,
        base_commit_sha=repository.last_indexed_sha or "",
    )

    try:
        graph = build_graph(deps)
        final_state: AgentState = invoke_graph(graph, state)
    except Exception as exc:
        logger.exception("Agent run %s failed", run.id)
        run.status = AgentRunStatus.failed.value
        run.error = str(exc)
        session.flush()
        return run

    _persist_state(session, run, final_state)
    issue.category = final_state.get("category", issue.category)
    issue.priority = final_state.get("priority", issue.priority)

    last_step = final_state["trace"][-1]["step"] if final_state.get("trace") else ""
    if final_state.get("error"):
        run.status = AgentRunStatus.failed.value
    elif last_step in {"end_duplicate", "end_clarification"}:
        run.status = AgentRunStatus.ended.value
    elif last_step == "prepare_review":
        run.status = AgentRunStatus.review_required.value
    else:
        run.status = AgentRunStatus.completed.value

    run.completed_at = datetime.now(UTC)
    session.flush()
    return run


def build_review_package(session: Session, run: AgentRun) -> ReviewPackage:
    """Assemble everything a human needs to approve or reject."""
    from backend.app.models.issue import DuplicateCandidate

    issue = session.get(Issue, run.issue_id)
    duplicates = list(
        session.execute(
            select(DuplicateCandidate).where(DuplicateCandidate.issue_id == issue.id)
        ).scalars()
    )
    tests = next(
        (a for a in run.artifacts if a.artifact_type == "regression_test"), None
    )
    patch = next((a for a in run.artifacts if a.artifact_type == "patch"), None)
    sandbox_step = next(
        (s for s in reversed(run.steps) if s.node_name == "sandbox"), None
    )
    validate_step = next(
        (s for s in reversed(run.steps) if s.node_name == "validate"), None
    )
    localize_step = next(
        (s for s in reversed(run.steps) if s.node_name == "localize_code"), None
    )
    review_step = next(
        (s for s in reversed(run.steps) if s.node_name == "prepare_review"), None
    )

    validation_passed = bool(
        validate_step and validate_step.sanitized_output.startswith("Validation successful")
    )
    return ReviewPackage(
        run=run,
        issue_title=issue.title,
        issue_url=issue.url,
        category=issue.category,
        priority=issue.priority,
        duplicates=[
            {
                "candidate_issue_id": d.candidate_issue_id,
                "similarity_score": d.similarity_score,
                "review_status": d.review_status,
            }
            for d in duplicates
        ],
        relevant_files=(localize_step.detail.get("files", []) if localize_step else []),
        regression_test=tests.artifact_content if tests else "",
        proposed_patch=patch.artifact_content if patch else "",
        validation_passed=validation_passed,
        validation_output=sandbox_step.sanitized_output if sandbox_step else "",
        risks=(review_step.detail.get("risks", []) if review_step else []),
        tokens_used=run.token_usage,
    )


def approve_run(
    session: Session, run: AgentRun, user_id: int | None, comments: str = ""
) -> AgentRun:
    """Record approval, verify the artifact hash, publish the draft PR."""
    if run.status != AgentRunStatus.review_required.value:
        raise ValueError(f"run {run.id} is not awaiting approval (status={run.status})")

    patch = next((a for a in run.artifacts if a.artifact_type == "patch"), None)
    tests = next((a for a in run.artifacts if a.artifact_type == "regression_test"), None)
    approval = Approval(
        agent_run_id=run.id,
        user_id=user_id,
        approved_artifact_hash=artifact_hash(patch.artifact_content if patch else ""),
        decision="approved",
        comments=comments,
    )
    session.add(approval)
    session.flush()

    # Idempotency: if this run already produced a PR, return as-is.
    existing_pr = session.execute(
        select(PullRequest).where(PullRequest.agent_run_id == run.id)
    ).scalar_one_or_none()
    if existing_pr is not None:
        logger.info(
            "Run %s already has PR %s — skipping duplicate publication",
            run.id,
            existing_pr.github_pr_url,
        )
        run.status = AgentRunStatus.completed.value
        session.flush()
        return run

    settings = get_settings()
    if not settings.github_token:
        # No GitHub credentials (local demo): record the approval and skip
        # publication explicitly instead of failing against the API.
        run.status = AgentRunStatus.completed.value
        session.add(
            AgentStep(
                agent_run_id=run.id,
                node_name="create_draft_pr",
                status="skipped",
                sanitized_output=(
                    "Approval recorded; draft PR publication skipped "
                    "(no GitHub token configured)"
                ),
            )
        )
        session.flush()
        return run

    issue = session.get(Issue, run.issue_id)
    repository = session.get(Repository, run.repository_id)
    state = initial_state(
        run_id=run.id,
        repository_id=repository.id,
        issue_id=issue.id,
        repo_full_name=repository.full_name,
        issue_number=issue.github_issue_number,
        issue_title=issue.title,
        issue_body=issue.description,
        base_commit_sha=repository.last_indexed_sha or "",
    )
    state.update(
        trace=[
            {
                "step": s.node_name,
                "summary": s.sanitized_output,
                "detail": {},
                "at": s.created_at.isoformat(),
            }
            for s in run.steps
        ],
        tokens_used=run.token_usage,
        proposed_patch=patch.artifact_content if patch else "",
        generated_tests=tests.artifact_content if tests else "",
        approval_status="approved",
        approval_comment=comments,
    )

    deps = _build_deps(session, run, repository, None)
    result = create_draft_pr_node(state, deps)
    if result.get("error"):
        run.error = result["error"]
        run.status = AgentRunStatus.failed.value
        session.flush()
        return run

    pr_url = result["pr_url"]
    branch = f"reposage/issue-{issue.github_issue_number}-run-{run.id}"
    session.add(
        PullRequest(
            agent_run_id=run.id,
            github_pr_url=pr_url,
            branch_name=branch,
            status="draft",
        )
    )
    session.add(
        AgentStep(
            agent_run_id=run.id,
            node_name="create_draft_pr",
            status="completed",
            sanitized_output=f"Draft PR created: {pr_url}",
        )
    )
    session.add(
        AuditLog(
            user_id=user_id,
            repository_id=repository.id,
            action="pull_request_published",
            sanitized_metadata={
                    "run_id": run.id,
                    "pr_url": pr_url,
                    "artifact_hash": approval.approved_artifact_hash[:12],
                },
        )
    )
    run.status = AgentRunStatus.completed.value
    run.current_step = "create_draft_pr"
    session.flush()
    return run


def reject_run(
    session: Session, run: AgentRun, user_id: int | None, comments: str = ""
) -> AgentRun:
    if run.status != AgentRunStatus.review_required.value:
        raise ValueError(f"run {run.id} is not awaiting approval (status={run.status})")
    session.add(
        Approval(
            agent_run_id=run.id,
            user_id=user_id,
            decision="rejected",
            comments=comments,
        )
    )
    session.add(
        AuditLog(
            user_id=user_id,
            repository_id=run.repository_id,
            action="agent_run_rejected",
            sanitized_metadata={"run_id": run.id},
        )
    )
    run.status = AgentRunStatus.rejected.value
    session.flush()
    return run
