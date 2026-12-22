# RepoSage developer commands. Python tooling runs inside .venv.

.PHONY: setup dev migrate test lint evaluate down seed-demo

VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

setup: ## Create venv, install dependencies, start postgres/redis
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	docker compose up -d db redis
	$(MAKE) migrate

migrate: ## Apply Alembic migrations
	$(PY) -m alembic -c backend/migrations/alembic.ini upgrade head

dev: ## Run backend + worker + frontend locally
	docker compose up -d db redis
	$(PY) -m uvicorn backend.app.main:app --reload --port 8000

worker: ## Run the Celery worker
	$(PY) -m celery -A backend.app.workers.celery_app worker --loglevel=info

frontend: ## Run the Vite dev server
	cd frontend && npm install && npm run dev

test: ## Run the backend test suite
	$(PY) -m pytest backend/tests -v

lint: ## Ruff + TypeScript checks
	$(PY) -m ruff check backend evaluations scripts
	cd frontend && npx tsc --noEmit

evaluate: ## Run retrieval/classification evaluation harness
	$(PY) -m evaluations.run_evaluation

seed-demo: ## Index the bundled demo repository in demo mode
	$(PY) scripts/seed_demo.py

down: ## Stop compose services
	docker compose down
