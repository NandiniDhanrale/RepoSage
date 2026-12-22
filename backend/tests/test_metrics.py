import pytest

from evaluations.metrics import (
    agent_success_rate,
    mean_reciprocal_rank,
    precision_recall_f1,
    recall_at_k,
)
from evaluations.metrics import test_pass_rate as sandbox_pass_rate


def test_precision_recall_f1():
    predicted = ["bug", "bug", "feature", "bug"]
    expected = ["bug", "feature", "feature", "bug"]
    precision, recall, f1 = precision_recall_f1(predicted, expected, "bug")
    assert precision == pytest.approx(2 / 3)
    assert recall == 1.0
    assert 0.79 < f1 < 0.81


def test_recall_at_k():
    retrieved = [["a", "b", "c"], ["x", "y"], ["z"]]
    relevant = [{"b"}, {"q"}, {"z"}]
    assert recall_at_k(retrieved, relevant, k=1) == pytest.approx(1 / 3)
    assert recall_at_k(retrieved, relevant, k=3) == pytest.approx(2 / 3)


def test_mrr():
    retrieved = [["a", "b"], ["c", "d"]]
    relevant = [{"b"}, {"c"}]
    assert mean_reciprocal_rank(retrieved, relevant) == pytest.approx((1 / 2 + 1) / 2)


def test_agent_success_rate_excludes_rejections():
    statuses = ["completed", "failed", "completed", "rejected", "review_required"]
    assert agent_success_rate(statuses) == pytest.approx(2 / 3)


def test_sandbox_pass_rate():
    assert sandbox_pass_rate([{"passed": True}, {"passed": False}]) == 0.5
    assert sandbox_pass_rate([]) == 0.0
