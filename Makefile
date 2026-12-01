# Every target runs from the repository root. Python commands run through uv,
# which pins Python 3.12 from backend/pyproject.toml.
#
# `make up` is the only command a first install needs: it runs the other targets
# in order and then the three long-running processes together. There is no start
# script - the recipes below are the single definition of every command, and
# `up` reaches them through make itself.
.DEFAULT_GOAL := help
BACKEND := backend
FRONTEND := frontend
UV := uv run --project $(BACKEND)
COMPOSE := docker compose

BACKEND_VENV := $(BACKEND)/.venv
NODE_MODULES := $(FRONTEND)/node_modules

# The three processes `make up` runs at once, and the goals it runs before them.
SERVICES := api worker web
STARTUP_GOALS := install db migrate
# The seed reaches the live price vendor, so a start asks it to do nothing once
# any bar is stored; QP_SKIP_SEED=1 leaves the step out of the start entirely.
SEED_ARGS ?=
STARTUP_SEED_ARGS := --only-when-empty
ifneq ($(QP_SKIP_SEED),1)
STARTUP_GOALS += seed
endif

# Needed before anything can start, named so a missing one is reported once.
REQUIRED_TOOLS := docker uv npm

# Loopback and ports only for the line `make up` prints; the processes read
# their own settings from the environment or .env with the QP_ prefix.
API_HOST ?= 127.0.0.1
API_PORT ?= 8000
WEB_PORT ?= 5173

DB_READY_TIMEOUT_SECONDS := 60

# Where a debugger attaches. The worker takes the next port so both can be
# debugged at once. Loopback only: an open debug port is remote code execution.
DEBUG_HOST := 127.0.0.1
DEBUG_PORT ?= 5678
WORKER_DEBUG_PORT ?= 5679
# -Xfrozen_modules=off and the validation switch are debugpy's own advice: with
# frozen modules on it warns that it may miss breakpoints.
DEBUG_ENV := PYDEVD_DISABLE_FILE_VALIDATION=1
DEBUG_SERVER := python -Xfrozen_modules=off -m debugpy --listen

.PHONY: help up down tools install db db-stop migrate seed api api-debug \
	worker worker-debug web test test-web check check-api check-web fmt fmt-web api-types

help: ## List the targets
	@grep -hE '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk -F':.*?## ' '{printf "  %-10s %s\n", $$1, $$2}'

up: tools ## Everything in one command: install, Postgres, migrations, seed, then api, worker and web
	@$(MAKE) -j1 $(STARTUP_GOALS) SEED_ARGS=$(STARTUP_SEED_ARGS)
	@echo
	@echo "app  http://$(API_HOST):$(WEB_PORT)"
	@echo "api  http://$(API_HOST):$(API_PORT)/health"
	@echo "Ctrl-C stops all three."
	@echo
	@$(MAKE) -j$(words $(SERVICES)) $(SERVICES)

down: db-stop ## Stop Postgres, keeping the volume (Ctrl-C stops the three processes)

tools: ## Check that every tool a start needs is on PATH
	@for tool in $(REQUIRED_TOOLS); do \
		command -v $$tool >/dev/null || { echo "$$tool is required and was not found on PATH" >&2; exit 1; }; \
	done

# Installing is the slowest step, so it is a file target: it runs on a first
# clone and again only when the dependency list it was built from changes.
$(BACKEND_VENV): $(BACKEND)/pyproject.toml
	cd $(BACKEND) && uv sync --all-extras
	@touch $@

$(NODE_MODULES): $(FRONTEND)/package.json
	cd $(FRONTEND) && npm install
	@touch $@

install: $(BACKEND_VENV) $(NODE_MODULES) ## Install backend and frontend dependencies

db: ## Start Postgres and wait for it to accept connections
	$(COMPOSE) up -d postgres
	@for _ in $$(seq $(DB_READY_TIMEOUT_SECONDS)); do \
		$(COMPOSE) exec -T postgres pg_isready -q && echo "postgres ready" && exit 0; \
		sleep 1; \
	done; \
	echo "postgres did not accept connections within $(DB_READY_TIMEOUT_SECONDS)s" >&2; exit 1

db-stop: ## Stop Postgres, keeping the volume
	$(COMPOSE) stop postgres

migrate: ## Apply every Alembic revision
	cd $(BACKEND) && uv run alembic upgrade head

seed: ## Sync the calendar, one symbol and the benchmark so a fresh clone has something to backtest
	$(UV) python -m scripts.seed_demo $(SEED_ARGS)

api: ## Run the FastAPI process
	$(UV) python -m app.main

# --wait-for-client, so a breakpoint on a startup path is reached rather than
# passed before the debugger is there. Nothing serves until you attach.
api-debug: ## Run the API, waiting for a debugger to attach before it serves
	@echo "waiting for a debugger on $(DEBUG_HOST):$(DEBUG_PORT)"
	$(DEBUG_ENV) $(UV) $(DEBUG_SERVER) $(DEBUG_HOST):$(DEBUG_PORT) --wait-for-client -m app.main

worker: ## Run the job worker process
	$(UV) python -m app.worker

# One worker, whatever the environment says: above one they run on threads, and
# stepping through a job is only legible on the main thread (S-6.18).
worker-debug: ## Run the worker, waiting for a debugger to attach before it claims
	@echo "waiting for a debugger on $(DEBUG_HOST):$(WORKER_DEBUG_PORT)"
	QP_WORKER_CONCURRENCY=1 $(DEBUG_ENV) $(UV) $(DEBUG_SERVER) $(DEBUG_HOST):$(WORKER_DEBUG_PORT) --wait-for-client -m app.worker

web: ## Run the Vite dev server
	cd $(FRONTEND) && npm run dev

test: ## Run the backend suite
	cd $(BACKEND) && uv run pytest -q

test-web: ## Run the frontend component suite
	cd $(FRONTEND) && npm test

check: check-api check-web ## The gate: both halves must pass

check-api: ## Backend gate: format, lint, types, layering, migrations, tests
	cd $(BACKEND) && uv run ruff format --check . && uv run ruff check . && uv run mypy app && uv run lint-imports && uv run alembic check && uv run pytest tests/unit tests/integration tests/api -q

check-web: ## Frontend gate: types, lint, format, tests, build
	cd $(FRONTEND) && npm run check

fmt: ## Format and auto-fix the backend
	cd $(BACKEND) && uv run ruff format . && uv run ruff check --fix .

fmt-web: ## Format the frontend
	cd $(FRONTEND) && npm run format:write

api-types: ## Regenerate src/types/api.ts from the running API's OpenAPI document
	cd $(FRONTEND) && npm run api-types
