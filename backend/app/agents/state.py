"""Typed shared state for the RepoSage LangGraph workflow.

Authoritative persistence lives in the agent_runs/agent_steps PostgreSQL
tables; this state object is the in-flight representation LangGraph passes
between nodes and checkpoints.
"""

from __future__ import annotations

from typing import Any, TypedDict


class TraceEntry(TypedDict):
    step: str
    summary: str
    detail: dict[str, Any]
    at: str  # iso8601


class AgentState(TypedDict, total=False):
    # Identity / input
    run_id: int
    user_id: int | None
    repository_id: int
    issue_id: int
    repo_full_name: str
    base_commit_sha: str
    issue_number: int
    issue_title: str
    issue_body: str

    # Issue classification agent output (validated against ClassificationResult)
    # one of: bug, feature_request, documentation, performance, security,
    # question, refactoring, testing, other
    category: str
    priority: str  # critical|high|medium|low
    classification_confidence: float
    classification_summary: str
    suggested_labels: list[str]
    missing_information: list[str]
    suggested_next_action: str
    actionable: bool
    clarification_message: str

    # Duplicate detection agent output
    duplicates: list[dict[str, Any]]
    is_duplicate: bool

    # Code localization agent output
    retrieved_context: list[dict[str, Any]]
    localization_uncertain: bool

    # Test generation agent output
    generated_tests: str

    # Patch generation agent output
    proposed_patch: str  # unified diff
    patch_risks: list[str]

    # Sandbox + validation agent output
    sandbox_passed: bool
    sandbox_output: str
    validation_summary: str
    # True when no sandbox is available: validation is unsupported, so the
    # repair loop must terminate and the run escalates to human review.
    validation_unsupported: bool
    retry_count: int

    # Review agent output
    review_summary: str

    # Human approval
    approval_status: str  # pending|approved|rejected|revision_requested
    approval_comment: str

    # Outcome
    pr_url: str
    error: str

    # Bookkeeping / budgets
    trace: list[TraceEntry]
    tokens_used: int
    estimated_cost_usd: float
