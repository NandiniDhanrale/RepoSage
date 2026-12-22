# Deployment

## Local (resource-efficient default)

Target: Linux laptop, 8 GB RAM, no GPU.

```bash
cp .env.example .env   # edit credentials
make setup             # venv + deps + postgres/redis containers + migrations
make dev               # API :8000
make worker            # terminal 2
make frontend          # terminal 3, UI :5173
```

Memory footprint: postgres+pgvector ~150 MB, redis ~10 MB, backend ~250 MB, worker ~250 MB (+embedding model ~400 MB when sentence-transformers is active; demo mode avoids it).

## Docker Compose (single command)

```bash
docker compose up --build
```

Services: `db` (pgvector/pgvector:pg16), `redis`, `backend`, `worker`, `frontend` (nginx serving the built SPA, proxying `/api`).

### Optional observability profile

Langfuse tracing is opt-in and off by default:

```bash
docker compose --profile observability up
```

(adds a Langfuse-compatible hook configuration; see `docker-compose.yml`).

## Production notes

- Set `ENVIRONMENT=production` (adds `Secure` cookies), use a strong random `SECRET_KEY`.
- Put Postgres/Redis on managed instances; point `DATABASE_URL`/`REDIS_URL` at them.
- Terminate TLS at a reverse proxy in front of the backend and frontend.
- Run ≥2 Celery workers; the webhook endpoint enqueues work and answers within GitHub's 10 s limit.
- Replace the in-memory rate limiter/OAuth state store with Redis (see security.md).
- The worker needs Docker socket access to launch sandboxes; if that's unacceptable, set `SANDBOX_ENABLED=false` — validation is then honestly marked unsupported.
- Embedding model downloads at first use; bake it into the image or pre-pull to avoid cold-start latency.

## Upgrading

```bash
alembic -c backend/migrations/alembic.ini upgrade head
```

Migrations are additive; downgrade paths exist but data in dropped tables is lost.
