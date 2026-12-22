from backend.app.agents.supervisor import (
    route_after_actionable,
    route_after_duplicates,
    route_after_validation,
)
from backend.app.core.config import get_settings


def test_duplicate_short_circuits_before_patching():
    assert route_after_duplicates({"is_duplicate": True}) == "end_duplicate"
    assert route_after_duplicates({"is_duplicate": False}) == "check_actionable"


def test_non_actionable_goes_to_clarification():
    assert route_after_actionable({"actionable": True}) == "localize_code"
    assert route_after_actionable({"actionable": False}) == "end_clarification"


def test_validation_routing_success_and_retry():
    assert route_after_validation({"sandbox_passed": True}) == "prepare_review"
    assert (
        route_after_validation({"sandbox_passed": False, "retry_count": 0})
        == "generate_patch"
    )


def test_validation_bounded_by_retry_cap():
    max_retries = get_settings().agent_max_retries
    assert (
        route_after_validation({"sandbox_passed": False, "retry_count": max_retries})
        == "prepare_review"
    )


def test_validation_bounded_by_token_budget():
    budget = get_settings().agent_token_budget
    assert (
        route_after_validation(
            {"sandbox_passed": False, "retry_count": 0, "tokens_used": budget}
        )
        == "prepare_review"
    )


def test_unsupported_validation_escalates_without_looping():
    # Regression: with no sandbox available the repair loop must not spin
    # forever — escalate straight to human review (LangGraph recursion
    # limit was hit in an end-to-end run before this guard existed).
    assert (
        route_after_validation({"sandbox_passed": False, "validation_unsupported": True})
        == "prepare_review"
    )
