"""Supervisor / router: routing policy and execution budgets.

Determines the workflow path after each stage, enforces bounded retries and
the token budget, and terminates cleanly on duplicates, non-actionable
issues, exhausted budgets, or failure. Centralizing routing keeps graph.py
declarative.
"""

from __future__ import annotations

from backend.app.agents.state import AgentState
from backend.app.core.config import get_settings


def route_after_duplicates(state: AgentState) -> str:
    """Potential duplicate → end early with a suggestion for human review."""
    if state.get("is_duplicate"):
        return "end_duplicate"
    return "check_actionable"


def route_after_actionable(state: AgentState) -> str:
    """Non-actionable issues end with a clarification request."""
    if state.get("actionable"):
        return "localize_code"
    return "end_clarification"


def route_after_validation(state: AgentState) -> str:
    settings = get_settings()
    if state.get("sandbox_passed"):
        return "prepare_review"
    if state.get("validation_unsupported"):
        # No safe execution environment: never loop — escalate the
        # unvalidated patch to human review with the evidence gap noted.
        return "prepare_review"
    over_retries = state.get("retry_count", 0) >= settings.agent_max_retries
    over_budget = state.get("tokens_used", 0) >= settings.agent_token_budget
    if over_retries or over_budget:
        # Budget exhausted: escalate to review with the failure evidence
        # rather than looping or failing silently.
        return "prepare_review"
    return "generate_patch"  # bounded repair loop with failure feedback


def route_after_approval(state: AgentState) -> str:
    if state.get("approval_status") == "approved":
        return "create_draft_pr"
    return "end_rejected"
