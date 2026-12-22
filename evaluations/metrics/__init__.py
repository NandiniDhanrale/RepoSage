"""Evaluation metrics from the project brief.

Pure functions so they can drive both offline evaluation harnesses and CI
regression checks: precision/recall/F1 for classification, Recall@K and MRR
for retrieval, duplicate-detection F1, and agent success-rate helpers.
"""

from __future__ import annotations


def precision_recall_f1(
    predicted: list[str], expected: list[str], label: str
) -> tuple[float, float, float]:
    """Per-label precision, recall and F1 for single-label classification."""
    tp = sum(1 for p, e in zip(predicted, expected, strict=False) if p == label and e == label)
    fp = sum(1 for p, e in zip(predicted, expected, strict=False) if p == label and e != label)
    fn = sum(1 for p, e in zip(predicted, expected, strict=False) if p != label and e == label)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def recall_at_k(
    retrieved: list[list[str]], relevant: list[set[str]], k: int
) -> float:
    """Fraction of queries whose relevant item appears in the top-k."""
    if not relevant:
        return 0.0
    hits = sum(
        1 for docs, rel in zip(retrieved, relevant, strict=False) if rel & set(docs[:k])
    )
    return hits / len(relevant)


def mean_reciprocal_rank(
    retrieved: list[list[str]], relevant: list[set[str]]
) -> float:
    """MRR over ranked retrieval results."""
    total = 0.0
    for docs, rel in zip(retrieved, relevant, strict=False):
        for rank, doc in enumerate(docs, start=1):
            if doc in rel:
                total += 1.0 / rank
                break
    return total / len(retrieved) if retrieved else 0.0


def agent_success_rate(statuses: list[str]) -> float:
    """Fraction of agent runs that completed (PR created), excluding
    human rejections from the denominator as policy, not failure."""
    decided = [s for s in statuses if s in {"completed", "failed"}]
    if not decided:
        return 0.0
    return sum(1 for s in decided if s == "completed") / len(decided)


def test_pass_rate(sandbox_results: list[dict]) -> float:
    if not sandbox_results:
        return 0.0
    return sum(1 for r in sandbox_results if r.get("passed")) / len(sandbox_results)


def mean_tokens_per_issue(token_counts: list[int]) -> float:
    return sum(token_counts) / len(token_counts) if token_counts else 0.0
