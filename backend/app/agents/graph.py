"""LangGraph orchestration of the RepoSage workflow.

    load_context → classify → detect_duplicates
        → duplicate?      → END (suggest existing issues)
        → actionable?     → END (request clarification)
        → localize_code → generate_tests → generate_patch
        → run_sandbox → validate ⇄ bounded repair loop
        → prepare_review → END (human approval gate)
        → create_draft_pr (phase 2, after explicit approval)

Checkpoints (MemorySaver keyed by run id) let interrupted runs resume;
PostgreSQL agent_runs/agent_steps hold the authoritative durable state.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backend.app.agents import supervisor
from backend.app.agents.classifier import classify_issue
from backend.app.agents.code_localizer import localize_code
from backend.app.agents.duplicate_detector import detect_duplicates
from backend.app.agents.llm import LLMClient
from backend.app.agents.patch_generator import generate_patch
from backend.app.agents.review import prepare_review
from backend.app.agents.state import AgentState
from backend.app.agents.test_generator import generate_tests
from backend.app.agents.validation import validate_results
from backend.app.core.config import get_settings
from backend.app.ingestion.embeddings import EmbeddingProvider
from sandbox.runner import SandboxRunner

WORKFLOW_VERSION = "v1"


def _now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class WorkflowDeps:
    """Everything the workflow needs that isn't part of the state."""

    session: Session
    llm: LLMClient | None = None
    embedding_provider: EmbeddingProvider | None = None
    sandbox_runner: SandboxRunner | None = None
    # (repo_full_name, file_paths) -> {path: content}; supplies full files
    # to the sandbox, since the index stores chunks rather than whole files.
    file_provider: Callable[[str, list[str]], dict[str, str]] | None = None
    # (state) -> pr_url; creates the GitHub draft PR after human approval.
    draft_pr_creator: Callable[[AgentState], str] | None = None


def load_context(state: AgentState) -> dict:
    """Entry node: sanity-check inputs and seed the trace."""
    return {
        "trace": [
            *state.get("trace", []),
            {
                "step": "load_context",
                "summary": (
                    f"Loaded issue #{state['issue_number']} and repository "
                    f"{state['repo_full_name']}"
                ),
                "detail": {"base_commit_sha": state.get("base_commit_sha", "")},
                "at": _now(),
            },
        ]
    }


def assess_actionable(state: AgentState) -> dict:
    """Node marking the actionable decision point for the trace."""
    actionable = state.get("actionable", False)
    return {
        "trace": [
            *state.get("trace", []),
            {
                "step": "check_actionable",
                "summary": (
                    "Issue is actionable"
                    if actionable
                    else "Issue is not actionable — clarification requested"
                ),
                "detail": {"missing_information": state.get("missing_information", [])},
                "at": _now(),
            },
        ]
    }


def end_duplicate(state: AgentState) -> dict:
    links = ", ".join(f"#{d['number']}" for d in state.get("duplicates", []))
    return {
        "trace": [
            *state.get("trace", []),
            {
                "step": "end_duplicate",
                "summary": f"Potential duplicate of {links} — suggest reviewing those issues",
                "detail": {"duplicates": state.get("duplicates", [])},
                "at": _now(),
            },
        ]
    }


def end_clarification(state: AgentState) -> dict:
    return {
        "trace": [
            *state.get("trace", []),
            {
                "step": "end_clarification",
                "summary": state.get(
                    "clarification_message", "Clarification required before proceeding"
                ),
                "detail": {},
                "at": _now(),
            },
        ]
    }


def run_sandbox_node(state: AgentState, deps: WorkflowDeps) -> dict:
    retry_count = state.get("retry_count", 0)
    if deps.sandbox_runner is None or deps.file_provider is None:
        # Safe execution unavailable: mark validation unsupported rather
        # than running arbitrary code on the host (brief, module K).
        return {
            "sandbox_passed": False,
            "validation_unsupported": True,
            "sandbox_output": "sandbox disabled; validation unsupported in this environment",
            "trace": [
                *state.get("trace", []),
                {
                    "step": "sandbox",
                    "summary": "Sandbox unavailable — validation marked unsupported",
                    "detail": {},
                    "at": _now(),
                },
            ],
        }
    paths = sorted({c["file_path"] for c in state.get("retrieved_context", [])})
    source_files = deps.file_provider(state["repo_full_name"], paths)
    result = deps.sandbox_runner.run(
        source_files=source_files,
        patch=state.get("proposed_patch", ""),
        test_module=state.get("generated_tests", ""),
    )
    settings = get_settings()
    tokens = state.get("tokens_used", 0)
    return {
        "sandbox_passed": result.passed,
        "sandbox_output": result.output or result.error,
        "retry_count": retry_count + (0 if result.passed else 1),
        "estimated_cost_usd": tokens / 1_000_000 * settings.llm_cost_per_million_tokens,
        "trace": [
            *state.get("trace", []),
            {
                "step": "sandbox",
                "summary": (
                    "Tests passed in sandbox"
                    if result.passed
                    else f"Sandbox failure (attempt {retry_count + 1})"
                ),
                "detail": {
                    "exit_code": result.exit_code,
                    "duration_seconds": result.duration_seconds,
                },
                "at": _now(),
            },
        ],
    }


def create_draft_pr_node(state: AgentState, deps: WorkflowDeps) -> dict:
    """Phase 2 entry point, invoked after approval_status == 'approved'."""
    if deps.draft_pr_creator is None:
        return {"error": "draft PR creation is not configured"}
    try:
        pr_url = deps.draft_pr_creator(state)
    except Exception as exc:  # GitHub API failures surface to the reviewer
        return {"error": str(exc)}
    return {
        "pr_url": pr_url,
        "trace": [
            *state.get("trace", []),
            {
                "step": "create_draft_pr",
                "summary": f"Draft PR created: {pr_url}",
                "detail": {"pr_url": pr_url},
                "at": _now(),
            },
        ],
    }


def build_graph(deps: WorkflowDeps, checkpointer=None):
    """Compile the autonomous phase of the workflow as a LangGraph."""
    from langgraph.graph import END, StateGraph

    builder = StateGraph(AgentState)

    builder.add_node("load_context", load_context)
    builder.add_node("classify", lambda s: classify_issue(s, deps.llm))
    builder.add_node(
        "detect_duplicates",
        lambda s: detect_duplicates(s, deps.session, deps.embedding_provider),
    )
    builder.add_node("check_actionable", assess_actionable)
    builder.add_node("end_duplicate", end_duplicate)
    builder.add_node("end_clarification", end_clarification)
    builder.add_node(
        "localize_code",
        lambda s: localize_code(s, deps.session, deps.embedding_provider),
    )
    builder.add_node("generate_tests", lambda s: generate_tests(s, deps.llm))
    builder.add_node("generate_patch", lambda s: generate_patch(s, deps.llm))
    builder.add_node("run_sandbox", lambda s: run_sandbox_node(s, deps))
    builder.add_node("validate", validate_results)
    builder.add_node("prepare_review", prepare_review)

    builder.set_entry_point("load_context")
    builder.add_edge("load_context", "classify")
    builder.add_edge("classify", "detect_duplicates")
    builder.add_conditional_edges(
        "detect_duplicates",
        supervisor.route_after_duplicates,
        {"end_duplicate": "end_duplicate", "check_actionable": "check_actionable"},
    )
    builder.add_conditional_edges(
        "check_actionable",
        supervisor.route_after_actionable,
        {"localize_code": "localize_code", "end_clarification": "end_clarification"},
    )
    builder.add_edge("localize_code", "generate_tests")
    builder.add_edge("generate_tests", "generate_patch")
    builder.add_edge("generate_patch", "run_sandbox")
    builder.add_edge("run_sandbox", "validate")
    builder.add_conditional_edges(
        "validate",
        supervisor.route_after_validation,
        {"prepare_review": "prepare_review", "generate_patch": "generate_patch"},
    )
    builder.add_edge("prepare_review", END)
    builder.add_edge("end_duplicate", END)
    builder.add_edge("end_clarification", END)

    if checkpointer is None:
        try:
            from langgraph.checkpoint.memory import MemorySaver

            checkpointer = MemorySaver()
        except ImportError:  # checkpoint extras not installed
            checkpointer = None
    return builder.compile(checkpointer=checkpointer)


def invoke_graph(graph, state: AgentState) -> AgentState:
    """Run the graph with a checkpoint thread id derived from the run."""
    config = {"configurable": {"thread_id": f"run-{state.get('run_id', 'anon')}"}}
    return graph.invoke(state, config=config)


def initial_state(
    *,
    run_id: int,
    repository_id: int,
    issue_id: int,
    repo_full_name: str,
    issue_number: int,
    issue_title: str,
    issue_body: str,
    user_id: int | None = None,
    base_commit_sha: str = "",
) -> AgentState:
    return AgentState(
        run_id=run_id,
        user_id=user_id,
        repository_id=repository_id,
        issue_id=issue_id,
        repo_full_name=repo_full_name,
        issue_number=issue_number,
        issue_title=issue_title,
        issue_body=issue_body,
        base_commit_sha=base_commit_sha,
        trace=[],
        tokens_used=0,
        estimated_cost_usd=0.0,
        retry_count=0,
        approval_status="pending",
    )
