# Progress & honest status

_Last updated: scaffold release verified end-to-end on the docker-compose database._

## Implemented and verified locally

| Area | What works | Verification |
|---|---|---|
| Schema | 15-table PostgreSQL schema + Alembic migration, zero model/migration drift | `alembic upgrade head` executed against compose Postgres |
| Ingestion | tree-sitter parsing, syntax-aware chunking w/ overlap, sha256 incremental reuse, secret-file exclusion | unit tests + live indexing of the demo repo into pgvector |
| Embeddings | hash-based demo provider; sentence-transformers provider (lazy import) | embedding unit tests + live pgvector writes |
| Retrieval | pgvector cosine + FTS hybrid with RRF fusion | live `/repositories/1/search` returns ranked chunks with file/line evidence |
| Classification | heuristic 9-category baseline + LLM validation path + missing-info detection | unit tests + live `/issues/1/classify` → bug/high |
| Agent workflow | full LangGraph pipeline: load_context → classify → detect_duplicates → check_actionable → localize_code → generate_tests → generate_patch → sandbox → validate → prepare_review | live runs persisted in agent_runs/agent_steps; non-actionable issues correctly end at clarification; validation-unsupported escalates to review without looping |
| Approval gate | review package, approve/reject, artifact-hash pinning, idempotent publication, explicit skip when no GitHub token | live approve → run `completed` with audit trail |
| API | full `/api/v1` surface (32 endpoints) incl. validation 422, webhook 401 rejection, correlation IDs | unit tests + live server checks |
| Security | HMAC webhook verification (accept/reject), secret redaction, injection scanning | webhook security unit tests |
| Frontend | typed `/api/v1` client, 10 pages, TanStack Query, Monaco review, Recharts analytics | `tsc --noEmit` + `vite build` |
| Task queue | Celery + Redis worker executing `process_issue_task` | live end-to-end analyze run |

**Test results: 47 passed, 0 failed** (`pytest backend/tests` on Python 3.12) — offline unit suite. Live verification additionally executed: `ruff check` clean; uvicorn serving `/health` + OpenAPI; `docker compose config` validates; migrations applied to compose Postgres; demo seed indexed 3 files / 7 chunks; semantic search, classification, a full agent run to `review_required`, a non-actionable run ending at clarification, and approval completing with publication skipped (no token) — all against the real compose database. The evaluation harness produces real output: classification accuracy 0.875 on the seed dataset (see `evaluations/reports/`). All results on this page are actually executed, not asserted.

## Bugs found and fixed during end-to-end verification

- **Infinite repair loop**: when no sandbox is available, validation never incremented the retry count, so LangGraph spun until the recursion limit. Fixed with a `validation_unsupported` state flag that escalates straight to human review (regression test added).
- **Model/migration drift**: Alembic migration diverged from SQLAlchemy models (`indexed_at` vs `created_at`, renamed approval/installation columns). Migration rewritten to match models exactly; verified zero drift.
- **Celery include path** (`workers.tasks` → `backend.app.workers.tasks`) and **redis-py pin** bumped to 6.4.0 (kombu requires ≥6.1.0).
- **Approval without GitHub token** used to surface a raw 403; now publication is skipped explicitly with a clear audit note.

## Implemented but not yet exercised end-to-end

- **Hybrid retrieval quality** — RRF fusion runs live, but retrieval quality is not benchmarked without real embeddings; hash embeddings are not meaningful for recall measurement.
- **LLM-dependent output quality** — nodes implemented with heuristic fallbacks; real model quality untested without a provider key.
- **Sandbox execution** — implemented; requires Docker-in-Docker daemon access.
- **Draft PR publication against GitHub** — implemented with module-L verification steps; requires a real repo + token.

## Mocks / demo scaffolding (clearly labeled)

- `DEMO_MODE` uses hashing embeddings + heuristic agents; not valid for retrieval-quality measurement.
- Without an LLM, generated tests/patches are explicitly prefixed `DEMO-MODE` in the artifact content itself; `/ask` returns retrieval evidence with a note instead of fabricating an answer.

## Planned / not implemented

- GitHub App installation flow (currently PAT/OAuth token).
- Retrieval-quality benchmark datasets + published baselines.
- Multi-language AST parsing (Python only).
- Redis-backed rate limiting for multi-instance deployment.
- Sample screenshots/video of the frontend.

## Architectural decisions

See `docs/decisions/` and `docs/architecture.md`. Key ones: pgvector as single datastore, heuristic-first agents with schema-validated LLM outputs, approval artifact-hash pinning, draft-PR-only publication, fail-closed sandbox.

## Known issues

- OAuth state store and rate limiter are process-local (documented in security.md).
- SSE endpoint polls the DB (2 s interval) rather than using Postgres LISTEN/NOTIFY.
- Agent-run cancel only flips status when queued/running; in-flight graph nodes finish their current step.
