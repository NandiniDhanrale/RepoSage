# Classification baseline — measured results

**Dataset**: `evaluations/datasets/classification_seed.json` — 24 hand-labeled issues across all 9 categories.
**Method**: offline keyword heuristic (`backend/app/agents/classifier.py`, title-weighted prefix matching, label precedence). No LLM used.
**Command**: `python -m evaluations.run_evaluation --classification evaluations/datasets/classification_seed.json`
**Date**: 2026-12-23 · **Accuracy: 0.875 (21/24)**

| Category | Precision | Recall | F1 |
|---|---|---|---|
| bug | 1.0000 | 1.0000 | 1.0000 |
| documentation | 1.0000 | 1.0000 | 1.0000 |
| feature_request | 0.6000 | 1.0000 | 0.7500 |
| other | 1.0000 | 0.5000 | 0.6667 |
| performance | 0.7500 | 1.0000 | 0.8571 |
| question | 0.0000 | 0.0000 | 0.0000 |
| refactoring | 1.0000 | 1.0000 | 1.0000 |
| security | 1.0000 | 1.0000 | 1.0000 |
| testing | 1.0000 | 1.0000 | 1.0000 |

## Known weaknesses (observed, not hidden)

- `question` recall is 0/2: both sample questions mention feature-ish terms in titles/bodies ("supported", "configure … memory limits") and get pulled into `feature_request`/`performance`. This is the honest ceiling of keyword heuristics — an LLM classifier is expected to fix exactly this class of error, and this baseline exists so that improvement is measurable rather than asserted.
- `other` recall 0.5/1.0: "Sponsorship inquiry" contains "would you" → `feature_request`.
- Labels in this seed set are single-person judgments; several rows are intentionally borderline.

## How to reproduce

```bash
make evaluate   # or: python -m evaluations.run_evaluation --classification evaluations/datasets/classification_seed.json
```

Retrieval baselines (TF-IDF vs vector vs hybrid RRF) are pending: they require the compose database and will be published here only when actually measured.
