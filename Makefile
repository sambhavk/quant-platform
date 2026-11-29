# Every target runs from the repository root. Python commands run through uv,
# which pins Python 3.12 from backend/pyproject.toml.
.DEFAULT_GOAL := help
BACKEND := backend
UV := uv run --project $(BACKEND)
COMPOSE := docker compose

.PHONY: help db db-stop migrate api worker web test check fmt seed install

help: ## List the targets
	@grep -hE '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk -F':.*?## ' '{printf "  %-10s %s\n", $$1, $$2}'

install: ## Install backend and frontend dependencies
	cd $(BACKEND) && uv sync --all-extras
	@test -d frontend && cd frontend && npm install || true

db: ## Start Postgres and wait for it to accept connections
	$(COMPOSE) up -d postgres
	@until $(COMPOSE) exec -T postgres pg_isready -q; do sleep 1; done
	@echo "postgres ready"

db-stop: ## Stop Postgres, keeping the volume
	$(COMPOSE) stop postgres

migrate: ## Apply every Alembic revision
	cd $(BACKEND) && uv run alembic upgrade head

api: ## Run the FastAPI process
	$(UV) python -m app.main

worker: ## Run the job worker process
	$(UV) python -m app.worker

web: ## Run the Vite dev server
	cd frontend && npm run dev

seed: ## Sync the calendar and one symbol so a fresh clone has something to backtest
	$(UV) python -m scripts.seed_demo

test: ## Run the backend suite
	cd $(BACKEND) && uv run pytest -q

check: ## The gate: format, lint, types, layering, tests
	cd $(BACKEND) && uv run ruff format --check . && uv run ruff check . && uv run mypy app && uv run lint-imports && uv run alembic check && uv run pytest tests/unit tests/integration tests/api -q

fmt: ## Format and auto-fix
	cd $(BACKEND) && uv run ruff format . && uv run ruff check --fix .
