"""Offline evaluation harness.

Runs the metric suite in evaluations/metrics.py against labeled datasets
(JSON) so retrieval/classification quality is measured, not assumed —
the differentiator called out in the project brief.

Dataset formats:
  classification: [{"title": ..., "body": ..., "labels": [...], "expected": "bug"}]
  retrieval:      [{"query": ..., "relevant": ["path::symbol", ...]}]

Usage:
    python -m evaluations.run_evaluation --classification data/classification.json
"""

from __future__ import annotations

import argparse
import json

from backend.app.agents.classifier import heuristic_classify
from evaluations.metrics import precision_recall_f1


def evaluate_classification(dataset_path: str) -> dict:
    with open(dataset_path) as fh:
        rows = json.load(fh)
    predicted = [
        heuristic_classify(r["title"], r.get("body", ""), r.get("labels", [])).category
        for r in rows
    ]
    expected = [r["expected"] for r in rows]
    report = {}
    for label in sorted(set(expected)):
        p, r, f1 = precision_recall_f1(predicted, expected, label)
        report[label] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}
    accuracy = sum(p == e for p, e in zip(predicted, expected, strict=False)) / len(expected)
    report["accuracy"] = round(accuracy, 4)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="RepoSage evaluation harness")
    parser.add_argument("--classification", help="path to classification dataset JSON")
    args = parser.parse_args()
    if args.classification:
        report = evaluate_classification(args.classification)
        print(json.dumps(report, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
