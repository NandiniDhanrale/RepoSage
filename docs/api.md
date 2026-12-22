# API reference

Base: `/api/v1`. Auth: HTTP-only session cookie from GitHub OAuth (`GET /api/v1/auth/github`). Demo mode offers `GET /api/v1/auth/demo`. OpenAPI JSON is served at `/openapi.json`; a Postman collection is at `docs/postman_collection.json`.

## Auth

| Method | Path | Description |
|---|---|---|
| GET | `/auth/github` | Redirect to GitHub OAuth (state token CSRF protection) |
| GET | `/auth/github/callback` | OAuth callback; sets HTTP-only session cookie |
| GET | `/auth/me` | Current user (or `{demo_mode: true}`) |
| POST | `/auth/logout` | Clear session |

## Repositories

| Method | Path | Description |
|---|---|---|
| GET | `/repositories` | Paginated list |
| POST | `/repositories` | Connect `{full_name: "owner/repo"}` (validated format) |
| GET | `/repositories/{id}` | Detail |
| DELETE | `/repositories/{id}` | Disconnect + delete indexed data |
| POST | `/repositories/{id}/index` | Enqueue (re-)indexing |
| GET | `/repositories/{id}/index/status` | Files/chunks indexed, status, SHA |
| GET | `/repositories/{id}/overview` | Languages, modules, entry points, tests — evidence-backed |

## Search

| Method | Path | Description |
|---|---|---|
| POST | `/repositories/{id}/search` | `{query, method: semantic\|keyword\|hybrid, top_k}` → ranked chunks with real `source_url` citations |
| POST | `/repositories/{id}/ask` | `{question}` → answer + citations + `uncertainty` flag; without an LLM it returns retrieval evidence with an explicit note instead of fabricating |

## Issues

| Method | Path | Description |
|---|---|---|
| GET | `/repositories/{id}/issues` | Filter by `category`/`priority`, paginated |
| GET | `/issues/{id}` | Detail |
| POST | `/issues/{id}/classify` | On-demand classification (never writes GitHub labels) |
| GET | `/issues/{id}/duplicates` | Ranked duplicate candidates |
| POST | `/issues/{id}/analyze` | Enqueue the full agent workflow |

## Agent runs

| Method | Path | Description |
|---|---|---|
| GET | `/agent-runs` | Recent runs (with issue titles) |
| GET | `/agent-runs/{id}` | Detail incl. steps + artifacts |
| GET | `/agent-runs/{id}/steps` | Persisted step trace |
| GET | `/agent-runs/{id}/events` | SSE stream of step updates |
| POST | `/agent-runs/{id}/cancel` | Cancel a queued/running run |
| POST | `/agent-runs/{id}/retry` | Re-enqueue a failed/cancelled run's issue |

## Human approval

| Method | Path | Description |
|---|---|---|
| GET | `/agent-runs/{id}/review` | Review package: evidence, artifacts, validation output, risks |
| POST | `/agent-runs/{id}/approve` | Record approval + verified artifact hash → draft PR (idempotent) |
| POST | `/agent-runs/{id}/reject` | Record rejection |

## Pull requests & webhooks

| Method | Path | Description |
|---|---|---|
| GET | `/pull-requests` | Draft PRs created through the gate |
| POST | `/agent-runs/{id}/pull-request` | Always 409 — PRs are created by approval only |
| POST | `/webhooks/github` | HMAC-verified, delivery-deduplicated issue ingestion |

## Operational (unversioned)

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/ready` | DB reachability |
| GET | `/metrics` | Real counters: runs by status, tokens, estimated cost |

Error shape: `{"detail": "..."}` with appropriate status codes (401 unauthenticated/invalid signature, 403 unauthorized repo, 404 missing, 409 conflict/invalid state, 422 validation, 429 rate limited).
