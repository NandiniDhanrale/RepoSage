# Database schema

PostgreSQL 16 + pgvector. Managed by Alembic (`backend/migrations`). All vector queries are scoped to a single repository — cross-repository retrieval is never performed.

| Table | Purpose | Key columns / constraints |
|---|---|---|
| `users` | GitHub-authenticated users | `github_user_id` unique |
| `github_installations` | GitHub App installations | `installation_id` unique |
| `repositories` | connected repos | unique `(owner, name)`; `indexing_status`, `last_indexed_sha` |
| `repository_memberships` | access control | composite PK `(user_id, repository_id)`; role |
| `repository_files` | indexed file revisions | unique `(repository_id, commit_sha, file_path)`; `content_hash` (sha256) for incremental reindexing |
| `code_chunks` | embedded code units | FK `repository_file_id`; `symbol_name/type`, line range, `embedding vector(384)`, `embedding_model` |
| `issues` | synchronized issues | unique `(repository_id, github_issue_number)`; `category`, `priority`, `embedding vector(384)` |
| `duplicate_candidates` | similarity suggestions | `similarity_score`, `review_status` (pending/confirmed/rejected) — human decision recorded, never auto-close |
| `agent_runs` | workflow executions | `status` (queued/running/review_required/completed/ended/failed/cancelled/rejected), `retry_count`, `token_usage`, `estimated_cost_usd` |
| `agent_steps` | per-node trace | FK `agent_run_id`; duration, sanitized output, detail JSON |
| `generated_artifacts` | tests + patches | `artifact_type`, `content_hash` (sha256) |
| `approvals` | human decisions | `decision` (approved/rejected/revision_requested), `approved_artifact_hash` — verified before publication |
| `pull_requests` | published draft PRs | `github_pr_url`, `branch_name`, `status` |
| `webhook_events` | delivery dedup | `delivery_id` unique (replay protection) |
| `audit_logs` | mutation audit trail | user/repo/action + sanitized metadata JSON |

Indexes: `(owner, name)` on repositories; `(repository_id, file_path)` on repository_files; `(repository_id, category)` on issues; `status` on agent_runs; FK columns on steps/artifacts/approvals. pgvector cosine ops (`<=>`) back semantic search; Postgres FTS (`to_tsvector`/`ts_rank`) backs keyword search.

## Transactions

- Indexing runs as delete-then-reinsert per repository revision inside one transaction.
- Approval + publication steps are sequenced in one request; idempotency is enforced by the unique run→PR lookup, not by retries.
