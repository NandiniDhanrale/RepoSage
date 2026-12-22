# Requirements document

## Goal

An open-source, production-oriented agentic platform that keeps GitHub repositories healthy: it indexes Python code, triages incoming issues, detects duplicates, searches semantically, generates regression tests and candidate patches, validates them in isolation, and prepares human-approved draft pull requests.

## Functional requirements

1. **Repository connection** — connect `owner/repo`, index on demand, disconnect with data deletion.
2. **Indexing** — tree-sitter AST parsing (Python), syntax-aware chunking with overlap, embeddings in pgvector, sha256-based incremental reindexing, exclusion of secrets/binaries/oversized files.
3. **Retrieval** — semantic (vector), keyword (FTS) and hybrid (RRF fusion) search; results carry real GitHub source URLs.
4. **Q&A** — natural-language questions answered strictly from retrieved context with citations and an explicit uncertainty flag.
5. **Issue sync** — HMAC-verified webhooks, deduplicated deliveries, upserted issue rows, embedded at ingestion.
6. **Classification** — 9 categories (bug, feature_request, documentation, performance, security, question, refactoring, testing, other) + priority + missing-information detection; heuristic baseline, optional LLM validated against pydantic schemas.
7. **Duplicate detection** — cosine similarity over issue embeddings; suggestions with human review status, never auto-closing.
8. **Agent workflow** — persistent LangGraph execution with bounded retries and token budget; every step recorded with durations and costs.
9. **Human gate** — runs stop at `review_required`; review package includes patch, regression test, validation output, duplicates, risks. Approve ⇒ verified draft PR; reject ⇒ audited end.
10. **Publication** — verify base SHA, verify artifact hash unchanged, dedicated branch, only approved content committed, draft PR, idempotent.
11. **Observability** — SSE live trace, persisted steps/artifacts, metrics endpoint with real counters.
12. **Demo mode** — fully offline operation without paid credentials, clearly labeled.

## Non-functional requirements

- Runs on 8 GB RAM, no GPU, single host.
- Webhook endpoint answers in ≪10 s (heavy work in Celery).
- p95 search latency target < 1.5 s on a 1k-file repository (to be measured — see evaluations).
- No secrets in logs; no fabricated metrics anywhere in the UI.

## Out of scope (initial)

Non-Python languages in the AST parser, GitHub App installation flow, multi-node deployments, automatic PR merging.
