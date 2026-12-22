"""Validation agent: interpret sandbox results, decide retry vs escalation.

Bounded repair loop: the supervisor caps retries (agent_max_retries) and
the token budget (agent_token_budget); when either is exhausted the run
escalates to a human with the failure evidence instead of looping forever.
"""

from __future__ import annotations

from datetime import UTC

from backend.app.agents.state import AgentState


def validate_results(state: AgentState) -> dict:
    """LangGraph node: summarize validation outcome for routing + review."""
    passed = state.get("sandbox_passed", False)
    output = state.get("sandbox_output", "")
    retries = state.get("retry_count", 0)

    if passed:
        summary = "Validation successful: regression tests pass with the patch applied."
    else:
        tail = output.strip().splitlines()[-5:] if output.strip() else []
        summary = (
            f"Validation failed (attempt {retries}). "
            + ("Last output lines: " + " | ".join(tail) if tail else "No output captured.")
        )

    return {
        "validation_summary": summary,
        "trace": [
            *state.get("trace", []),
            {
                "step": "validate",
                "summary": summary,
                "detail": {"passed": passed, "retry_count": retries},
                "at": _now(),
            },
        ],
    }


def _now() -> str:
    from datetime import datetime

    return datetime.now(UTC).isoformat()
