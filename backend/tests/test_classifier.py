from backend.app.agents.classifier import heuristic_classify


def test_bug_keywords_classify_as_bug():
    result = heuristic_classify(
        "Login API returns a 500 error when the password field is empty",
        "The server crashes with an exception.",
        [],
    )
    assert result.category == "bug"
    assert result.priority in {"high", "critical"}
    assert result.confidence > 0.3


def test_feature_keywords_classify_as_feature_request():
    result = heuristic_classify(
        "Add support for exporting reports",
        "It would be nice to implement CSV export.",
        [],
    )
    assert result.category == "feature_request"
    assert result.priority == "medium"


def test_documentation_keywords():
    result = heuristic_classify("Fix typo in README documentation", "", [])
    assert result.category == "documentation"
    assert result.priority == "low"


def test_github_labels_take_precedence():
    result = heuristic_classify("Something vague", "unclear body", ["bug"])
    assert result.category == "bug"
    assert result.confidence == 0.95


def test_security_terms_are_critical():
    result = heuristic_classify("Security vulnerability allows data loss", "", [])
    assert result.category == "security"
    assert result.priority == "critical"


def test_unclassifiable_defaults_to_question():
    result = heuristic_classify("How do I X?", "wondering", [])
    assert result.category == "question"


def test_performance_keywords():
    result = heuristic_classify(
        "Endpoint is slow: latency regression after update", "", []
    )
    assert result.category == "performance"


def test_missing_information_detected_for_vague_bugs():
    result = heuristic_classify("app crashes", "it broke", [])
    assert "reproduction steps" in result.missing_information


def test_complete_bug_report_has_no_missing_info():
    result = heuristic_classify(
        "TypeError in parser",
        "Reproduction steps: run x. Stack trace attached. Version 1.2.",
        [],
    )
    assert result.missing_information == []
