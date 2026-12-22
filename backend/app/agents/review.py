"""Review agent: assemble the human approval package.

Summarizes proposed changes with evidence and limitations — no hidden
chain-of-thought, only observable artifacts: classification, duplicates,
localized files, generated tests, patch, validation results, risks.
"""

from __future__ import annotations

from datetime import UTC

from backend.app.agents.state import AgentState


def assess_risks(state: AgentState) -> list[str]:
    risks: list[str] = []
    if state.get("localization_uncertain"):
        risks.append(
            "Code localization had low confidence; the patch may target the wrong area."
        )
    if not state.get("sandbox_passed"):
        risks.append("Sandbox validation did not pass; the patch is unverified.")
    if state.get("retry_count", 0) > 0:
        risks.append(f"Required {state['retry_count']} repair attempt(s).")
    patch = state.get("proposed_patch", "")
    if not patch.strip() or patch.startswith("# DEMO-MODE"):
        risks.append("No real patch content (demo mode or LLM unavailable).")
    files_touched = sum(1 for line in patch.splitlines() if line.startswith("+++"))
    if files_touched > 3:
        risks.append(f"Patch touches {files_touched} files; review scope is large.")
    return risks


def prepare_review(state: AgentState) -> dict:
    """LangGraph node: build the review summary before the approval gate."""
    files = sorted({c["file_path"] for c in state.get("retrieved_context", [])})
    risks = assess_risks(state)
    summary_parts = [
        f"Issue #{state['issue_number']}: {state['issue_title']}",
        f"Category: {state.get('category', 'unclassified')} "
        f"({state.get('priority', 'unassigned')} priority)",
        f"Relevant files: {', '.join(files) or 'none found'}",
        f"Validation: {'passed' if state.get('sandbox_passed') else 'failed/not run'}",
    ]
    if risks:
        summary_parts.append(f"Risks: {'; '.join(risks)}")

    return {
        "review_summary": "\n".join(summary_parts),
        "patch_risks": risks,
        "approval_status": "pending",
        "trace": [
            *state.get("trace", []),
            {
                "step": "prepare_review",
                "summary": "Review package prepared — awaiting human approval",
                "detail": {"risks": risks, "files": files},
                "at": _now(),
            },
        ],
    }


def _now() -> str:
    from datetime import datetime

    return datetime.now(UTC).isoformat()
