# Implementation plan

## Technology selection and trade-offs

| Choice | Alternatives | Why |
|---|---|---|
| PostgreSQL + pgvector | Pinecone/Qdrant/Weaviate | one datastore; repo-scoped ACLs as WHERE clauses; no extra service |
| sentence-transformers MiniLM-L6-v2 | OpenAI ada | free, local, 384-dim, fast on CPU — fits the 8 GB/no-GPU constraint |
| LangGraph | plain chains / Temporal | conditional cycles + checkpointing + inspectable state machine |
| Celery + Redis | RQ / Dramatiq | mature, retries, scheduling; Redis already required |
| tree-sitter | regex chunking | real AST boundaries → symbol-level retrieval |
| FastAPI + pydantic | Flask/Django | async SSE, automatic OpenAPI, schema validation of LLM output |
| React + Vite + Tailwind + TanStack Query + Monaco | Next.js | simple static build; Monaco gives review-grade diff viewing |
| Docker sandbox | direct subprocess | network/memory/CPU isolation; fail-closed when unavailable |
| OpenRouter/Ollama/OpenAI-compatible LLM | single vendor | credential flexibility incl. fully local models |

## Milestones

1. **M1 Foundation** — schema, migrations, FastAPI skeleton, compose, CI, tests. ✅
2. **M2 Indexing + retrieval** — ingestion pipeline, hybrid search, repository overview. ✅ (schema/pipeline level; end-to-end needs compose environment)
3. **M3 Issue intelligence** — webhooks, classification, duplicate detection. ✅
4. **M4 Agent workflow** — LangGraph graph, persistence, SSE trace, cancel/retry. ✅
5. **M5 Test/patch/sandbox** — generation nodes, Docker validation, bounded repair loop. ✅ (LLM-dependent output quality)
6. **M6 Human gate + publication** — review package, approvals, artifact-hash verification, draft PRs. ✅
7. **M7 Frontend** — dashboard, search, issues, runs, review, analytics, settings. ✅ scaffold
8. **M8 Evaluation** — labeled datasets + measured baselines published in `evaluations/reports`. ⏳ not yet measured
9. **M9 Hardening** — GitHub App auth, Redis-backed rate limiting, multi-language parsing. ⏳ planned

## Prioritized backlog

| Priority | Item | Status |
|---|---|---|
| P0 | Offline unit test suite green | done (46 tests) |
| P0 | `/api/v1` surface + validation + webhook security | done |
| P0 | Schema + migration for 15 tables | done |
| P0 | Approval gate with artifact-hash pinning | done |
| P1 | End-to-end compose smoke test (backend+db+worker) | pending environment |
| P1 | Retrieval benchmark on labeled dataset (TF-IDF baseline vs vector vs hybrid) | pending measurement |
| P1 | Demo seed script + sample screenshots | pending |
| P2 | GitHub App installation flow | planned |
| P2 | Multi-language tree-sitter grammars | planned |
| P2 | Cost dashboard per repository | planned |

## Prerequisites and accounts

- Docker + Docker Compose; Python 3.11+; Node 20+.
- GitHub OAuth app (client id/secret) for sign-in; a PAT or GitHub App token with `repo` contents read/write for indexing + draft PRs.
- Optional: OpenRouter or OpenAI-compatible API key, or local Ollama. Not required in demo mode.

## Local development strategy (resource-efficient)

- Default embedding model runs on CPU; demo mode replaces it with deterministic hashing embeddings (zero memory cost).
- Indexing is incremental via content hashes — reindexing a changed repo reuses unchanged embeddings.
- Compose starts only db+redis by default; observability is behind a profile.
- Tests are offline-first: parser, chunker, classifier, routing, security, metrics all run without DB/LLM/Docker.
