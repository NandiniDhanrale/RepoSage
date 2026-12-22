# RepoSage

**Agentic AI for GitHub repository maintenance** — issue triage, duplicate detection, semantic code search, regression-test generation, sandbox validation, and human-approved draft pull requests.

RepoSage connects to a Python repository, indexes its code with tree-sitter + pgvector, ingests issues via verified webhooks, and runs a persistent LangGraph workflow that stops at a human approval gate before anything is ever written back to GitHub. It never auto-merges, never modifies the default branch, and never lets an LLM grant itself permissions.

## What it does

| Capability | How |
|---|---|
| Semantic code search | sentence-transformers embeddings in pgvector, fused with PostgreSQL FTS via Reciprocal Rank Fusion |
| Issue triage | 9-category classification (heuristic baseline + optional LLM, validated against pydantic schemas) |
| Duplicate detection | pgvector cosine similarity over issue embeddings; suggestions only — never auto-closes |
| Test + patch generation | localized retrieval → regression test → patch, validated in a Docker sandbox (no network, memory/CPU limits) |
| Human-in-the-loop | every write requires an approval whose artifact hash is re-verified before publishing a **draft** PR |
| Agent observability | every step persisted with durations, costs, retries; live SSE stream |

## Architecture

```mermaid
flowchart LR
    GH[GitHub repo + webhooks] -->|HMAC-verified events| API[FastAPI /api/v1]
    API --> W[Celery workers]
    W --> ING[Ingestion: tree-sitter parse, chunk, embed]
    ING --> PG[(PostgreSQL + pgvector)]
    W --> LG[LangGraph workflow]
    LG --> RET[Hybrid retrieval: vector + FTS/RRF]
    RET --> PG
    LG --> SBX[Docker sandbox: offline, resource-limited]
    LG --> GATE{Human approval gate}
    GATE -->|approve + artifact hash verified| PR[GitHub draft PR]
    GATE -->|reject| END1[Run ends, audited]
    UI[React dashboard] --> API
    MCP[MCP server] --> PG
```

The LangGraph workflow, database schema and agent internals are documented in [docs/architecture.md](docs/architecture.md).

## Quick start

Prerequisites: Docker + Docker Compose, Python 3.11+, Node 20+. Optimized for a laptop with 8 GB RAM and no GPU.

```bash
git clone <this repo> && cd RepoSage
cp .env.example .env          # fill in GitHub + optional LLM credentials
make setup                    # venv, deps, postgres+redis containers, migrations
make dev                      # API on :8000
make worker                   # second terminal
make frontend                 # third terminal — UI on :5173
```

**No paid credentials?** Set `DEMO_MODE=true` — deterministic hashing embeddings and heuristic agents power a clearly labeled local demo. Never use demo mode for retrieval-quality measurements.

### Makefile commands

`make setup` · `make dev` · `make worker` · `make frontend` · `make migrate` · `make test` · `make lint` · `make evaluate` · `make seed-demo` · `make down`

## Repository layout

```
backend/app/        FastAPI application
  api/              versioned /api/v1 REST endpoints + SSE
  agents/           LangGraph workflow (state, nodes, supervisor routing)
  ingestion/        GitHub loader, tree-sitter parser, chunker, embeddings
  retrieval/        semantic / keyword / hybrid (RRF) search
  mcp/              MCP server: read-only, execution, approval-gated privileged tools
  workers/          Celery background jobs
  services/         orchestration: indexing, search/ask, review/approve, publish
backend/migrations/ Alembic schema migrations (15 tables)
backend/tests/      offline unit tests (no DB/LLM/Docker required)
frontend/           React + TypeScript + Tailwind + TanStack Query + Monaco
sandbox/            Docker-isolated test runner (no network)
evaluations/        metrics, harness, datasets, reports
scripts/            developer utilities (seed-demo)
docs/               architecture, database, API, security, deployment, decisions
```

## Honest status

This project distinguishes clearly between implemented features, planned features and demo scaffolding — see [docs/PROGRESS.md](docs/PROGRESS.md). Test generation, patch generation and PR publication depend on an LLM provider; without one the pipeline stops transparently rather than fabricating output. Benchmark numbers appear only in `evaluations/reports/` when actually measured.

## Security

Webhook HMAC verification, delivery replay protection, least-privilege tokens, approval-gated mutations with artifact-hash verification, secret redaction, prompt-injection framing, sandboxed execution with no network. See [docs/security.md](docs/security.md) and [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE).
