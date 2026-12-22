# RepoSage Architecture

## System overview

```mermaid
flowchart TB
    subgraph External
        GH[GitHub: repos, issues, webhooks]
        LLM[LLM provider: OpenRouter / Ollama / OpenAI-compatible]
    end

    subgraph Frontend
        UI[React + TS + Tailwind + TanStack Query + Monaco]
    end

    subgraph Backend[FastAPI backend /api/v1]
        API[REST endpoints + SSE]
        AUTH[GitHub OAuth + HMAC webhook verification]
        subgraph Services
            ORCH[Run orchestration + approval gate]
            INTEL[Repository intelligence]
            SEARCHSVC[Search + Q&A]
        end
        subgraph Agents[LangGraph workflow]
            GRAPH[StateGraph: classify → duplicates → localize → tests → patch → sandbox → validate → review]
        end
        subgraph Ingestion
            LOAD[GitHub loader] --> PARSE[tree-sitter parser] --> CHUNK[syntax-aware chunker] --> EMB[embeddings]
        end
        subgraph Retrieval
            SEM[pgvector semantic] & KW[Postgres FTS] --> RRF[Reciprocal Rank Fusion]
        end
        MCP[MCP tools: read-only / execution / privileged]
    end

    subgraph Infra
        PG[(PostgreSQL + pgvector)]
        REDIS[(Redis)]
        CELERY[Celery workers]
        SBX[Docker sandbox: no network, mem/CPU limits]
    end

    UI --> API
    GH -->|webhooks| AUTH --> API
    API --> CELERY
    CELERY --> Ingestion --> PG
    CELERY --> ORCH --> GRAPH
    GRAPH --> Retrieval
    GRAPH --> SBX
    GRAPH -->|approval required| API
    API -->|approved only| GH
    GRAPH -.-> LLM
    MCP --> PG
    CELERY --- REDIS
```

## LangGraph agent workflow

```mermaid
stateDiagram-v2
    [*] --> load_context
    load_context --> classify
    classify --> detect_duplicates
    detect_duplicates --> end_duplicate: similar issue found (suggest only, never auto-close)
    detect_duplicates --> check_actionable: unique
    check_actionable --> end_clarification: not actionable (missing info)
    check_actionable --> localize_code: actionable
    localize_code --> generate_tests
    generate_tests --> generate_patch
    generate_patch --> run_sandbox
    run_sandbox --> validate
    validate --> prepare_review: tests pass
    validate --> generate_patch: retry (bounded by retries + token budget)
    validate --> prepare_review: budget exhausted
    prepare_review --> [*]: HUMAN APPROVAL GATE
    note right of prepare_review
        Run status: review_required.
        Nothing is written to GitHub until an
        authenticated human approves, and the
        approved artifact hash is re-verified.
    end note
```

Post-approval (separate phase, triggered by `POST /agent-runs/{id}/approve`):

```mermaid
sequenceDiagram
    participant H as Human reviewer
    participant API as FastAPI
    participant DB as PostgreSQL
    participant GH as GitHub
    H->>API: approve(run_id, comments)
    API->>DB: verify run status = review_required
    API->>DB: record Approval(decision, approved_artifact_hash)
    API->>GH: verify base branch SHA still valid
    API->>API: recompute artifact hash == approved hash?
    API->>GH: create branch reposage/issue-N-run-R
    API->>GH: commit exactly the approved test + patch
    API->>GH: open DRAFT pull request (never merged)
    API->>DB: PullRequest + AuditLog rows
    Note over API: Idempotent — a run with an existing PR returns it
```

## Database ER diagram (condensed)

```mermaid
erDiagram
    users ||--o{ repository_memberships : joins
    repositories ||--o{ repository_memberships : has
    github_installations ||--o{ repositories : installs
    repositories ||--o{ repository_files : indexes
    repository_files ||--o{ code_chunks : contains
    repositories ||--o{ issues : tracks
    issues ||--o{ duplicate_candidates : "similar to"
    repositories ||--o{ agent_runs : runs
    issues ||--o{ agent_runs : triggers
    agent_runs ||--o{ agent_steps : records
    agent_runs ||--o{ generated_artifacts : produces
    agent_runs ||--o{ approvals : requires
    agent_runs ||--o{ pull_requests : publishes
    users ||--o{ approvals : decides
    repositories ||--o{ audit_logs : audits
```

`code_chunks.embedding` and `issues.embedding` are `vector(384)` (all-MiniLM-L6-v2). Full column detail: [database.md](database.md).

## Design decisions

1. **PostgreSQL + pgvector over a dedicated vector DB** — one datastore for relational state *and* embeddings; per-repository scoping is a WHERE clause; fewer moving parts on an 8 GB laptop.
2. **LangGraph with durable Postgres state** — the graph checkpoints (`MemorySaver`) are best-effort resumability; `agent_runs`/`agent_steps` rows are the authoritative, inspectable record.
3. **Hybrid retrieval with RRF** — pure vector search misses exact identifiers; FTS misses paraphrases. RRF (k=60) fuses both without tuning weighted sums.
4. **Heuristic-first agents** — every agent has an offline heuristic baseline; LLM output is validated against pydantic schemas and only adopted when more confident. Demo mode needs zero paid credentials.
5. **Approval hash pinning** — the exact bytes a human approved are what get committed; anything else fails closed.
6. **Draft PRs only, never merge, never touch the default branch.**

## Module map

| Module | Path | Responsibility |
|---|---|---|
| A GitHub integration | `backend/app/integrations/github.py` | REST client, branch/commit/draft-PR via git data API |
| B Repository management | `api/repositories.py`, `services/ingestion_service.py` | connect, index, disconnect, status |
| C Ingestion | `backend/app/ingestion/` | loader → parser → chunker → embeddings (sha256 incremental reuse) |
| D Repository intelligence | `services/repository_intelligence.py` | overview with evidence paths |
| E Retrieval | `backend/app/retrieval/` | semantic, keyword, hybrid RRF |
| F Issue intelligence | `agents/classifier.py`, `agents/duplicate_detector.py` | 9-category classification, duplicate suggestions |
| G Code localization | `agents/code_localizer.py` | entity extraction → hybrid search |
| H Test generation | `agents/test_generator.py` | regression test from issue + context |
| I Patch generation | `agents/patch_generator.py` | unified diff constrained to localized files |
| J Sandbox validation | `sandbox/runner.py` | isolated Docker execution |
| K Orchestration | `agents/graph.py`, `services/agent_service.py` | LangGraph + durable state + bounded retries |
| L Publication | `integrations/github.py` + approval gate | verification sequence, draft PR, idempotency |
| M Observability | `api/agent_runs.py` SSE, `/metrics` | traces, token usage, cost estimates |
| N Frontend | `frontend/` | dashboard, search, review, analytics |
| O MCP | `backend/app/mcp/` | standardized agent tools |
