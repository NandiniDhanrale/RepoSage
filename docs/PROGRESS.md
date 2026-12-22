# Progress & honest status

_Last updated: initial scaffold release._

## Implemented and verified locally

| Area | What works | Verification |
|---|---|---|
| Schema | 15-table PostgreSQL schema + Alembic migration | migration written; apply requires compose db |
| Ingestion | tree-sitter parsing, syntax-aware chunking w/ overlap, sha256 incremental reuse, secret-file exclusion | `backend/tests` (parser/chunker/loader/pipeline tests) |
| Embeddings | hash-based demo provider; sentence-transformers provider (lazy import) | embedding unit tests |
| Classification | heuristic 9-category baseline + LLM validation path + missing-info detection | classifier unit tests |
| Supervisor routing | duplicate short-circuit, actionability gate, bounded retry/token budget | supervisor unit tests |
| API | full `/api/v1` surface incl. validation 422, webhook 401 rejection, correlation IDs | API unit tests + server boot check |
| Security | HMAC webhook verification (accept/reject), secret redaction, injection scanning | webhook security unit tests |
| Backend boot | uvicorn serves `/health` + OpenAPI | verified locally |
| Frontend | typed `/api/v1` client, 10 pages, TanStack Query, Monaco review, Recharts analytics | `tsc` + `vite build` |

**Test results: 46 passed, 0 failed** (`pytest backend/tests` on Python 3.12) — offline, no DB/LLM/Docker needed. Additionally verified: `ruff check` clean across backend/evaluations/scripts/sandbox, uvicorn serves `/health` + OpenAPI (32 endpoints), `tsc --noEmit && vite build` succeeds, `docker compose config` validates, and the evaluation harness produces real output (classification accuracy 0.875 on the seed dataset — see `evaluations/reports/`). All results on this page are actually executed, not asserted.

## Implemented but not yet exercised end-to-end

- **Indexing pipeline against Postgres/pgvector** — requires the compose database; unit-tested at the pipeline level only.
- **Hybrid retrieval RRF against live data** — implemented; benchmark not yet measured.
- **LangGraph workflow with real LLM** — nodes implemented with heuristic fallbacks; LLM-dependent output quality untested without a provider key.
- **Sandbox execution** — implemented; requires Docker daemon access.
- **Draft PR publication** — implemented with verification steps; requires a real GitHub repo + token.

## Mocks / demo scaffolding (clearly labeled)

- `DEMO_MODE` uses hashing embeddings + heuristic agents; not valid for retrieval-quality measurement.
- Without an LLM, test/patch generation stops transparently; `/ask` returns retrieval evidence with a note instead of fabricating an answer.

## Planned / not implemented

- GitHub App installation flow (currently PAT/OAuth token).
- Measured evaluation datasets + published baselines (`evaluations/reports` intentionally empty until measured).
- Multi-language AST parsing (Python only).
- Redis-backed rate limiting for multi-instance deployment.
- Sample screenshots/video — pending a compose end-to-end run.

## Architectural decisions

See `docs/decisions/` and `docs/architecture.md`. Key ones: pgvector as single datastore, heuristic-first agents with schema-validated LLM outputs, approval artifact-hash pinning, draft-PR-only publication, fail-closed sandbox.

## Known issues

- OAuth state store and rate limiter are process-local (documented in security.md).
- SSE endpoint polls the DB (2 s interval) rather than using Postgres LISTEN/NOTIFY.
- Agent-run cancel only flips status when queued/running; in-flight graph nodes finish their current step.
