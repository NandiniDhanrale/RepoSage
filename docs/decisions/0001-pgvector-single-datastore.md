# ADR 0001: PostgreSQL + pgvector as the single datastore

## Status

Accepted (initial scaffold).

## Context

Retrieval needs vector similarity; the platform also needs relational state (runs, approvals, artifacts, audit logs) with transactions and constraints. A dedicated vector database (Qdrant/Pinecone/Weaviate) adds a second stateful service, its own auth story, and cross-store consistency problems on an 8 GB laptop.

## Decision

Use PostgreSQL 16 with pgvector for both embeddings (`vector(384)`) and relational state. Hybrid retrieval combines pgvector cosine search with native Postgres FTS, fused via Reciprocal Rank Fusion.

## Consequences

- Repository-scoped authorization is a WHERE clause — retrieval can't leak across repos.
- One backup/restore story; transactions cover chunk+embedding writes.
- At very large scale (millions of chunks) an HNSW index or a dedicated vector store may outperform this; migration path is isolated in `backend/app/retrieval/`.
