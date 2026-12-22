# Evaluations

Quality is **measured, not assumed**. This directory contains:

- `metrics/` — precision/recall/F1, recall@k, MRR, agent success rate (rejections excluded), sandbox pass rate, mean tokens per issue.
- `datasets/` — labeled datasets (JSON). `classification_seed.json`: 24 hand-labeled issues across all 9 categories.
- `baselines/` — baseline implementations for comparison (e.g. TF-IDF retrieval) — populated when retrieval benchmarks run.
- `reports/` — **actual measured results**. `classification_baseline.md` is the measured heuristic-classifier baseline (accuracy 0.875, with honest weakness analysis).
- `run_evaluation.py` — the harness. Run it via `make evaluate`.

Rules: never publish numbers that were not produced by running the harness; never use demo-mode hashing embeddings for retrieval-quality measurements.
