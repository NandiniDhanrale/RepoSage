# Infrastructure

Local development runs entirely on Docker Compose (see `docker-compose.yml` at the repository root): PostgreSQL+pgvector, Redis, backend, Celery worker, frontend. No cloud infrastructure is required.

Production guidance (managed Postgres/Redis, TLS termination, multi-worker scaling, sandbox socket considerations) lives in `docs/deployment.md`. Terraform/Kubernetes manifests are deliberately out of scope for the MVP — add them here when the project targets a hosted deployment.
