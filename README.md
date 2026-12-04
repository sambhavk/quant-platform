# Quant Platform

A local-only research and backtesting platform for NSE cash-segment equities on daily bars. You
ingest adjusted daily OHLCV from Yahoo Finance into your own Postgres, compose strategies — either
rule-based over a catalog of indicators, or machine-learning strategies over built-in model families
— train them over explicit periods, and backtest them with an India-specific transaction-cost model
against a buy-and-hold of the symbol the strategy itself trades. Everything runs on one machine: a
FastAPI backend, a job worker, a React UI and Postgres. There is no authentication and no hosted
component.

## Prerequisites

- **Docker** (Postgres 16 runs in a container via `docker compose`)
- **Python 3.12** (`backend/pyproject.toml` requires `>=3.12,<3.13`), run through [uv](https://docs.astral.sh/uv/)
- **Node + npm** (frontend is React 19 / Vite 6 / TypeScript 5.7; no engines field pins a version)

`make up` checks that `docker`, `uv` and `npm` are on `PATH` before it does anything else.

Configuration: copy `.env.example` to `.env` and edit. Defaults work for local use. Every
application setting uses the `QP_` prefix and is read by `backend/app/config/settings.py`; the
`POSTGRES_SUPERUSER*` entries are only for the container bootstrap. `.env` is git-ignored.

## Quickstart

```bash
cp .env.example .env
make up
```

`make up` is the whole first install. It installs backend and frontend dependencies, starts the
Postgres container and waits for it, applies every Alembic revision, seeds the trading calendar plus
one symbol and `^NSEI`, the index the calendar comes from (only when no bars are stored yet —
`QP_SKIP_SEED=1` skips the step), and then runs the three processes together: the API, the job
worker and the Vite dev server.

- app: http://127.0.0.1:5173
- api health: http://127.0.0.1:8000/health

Ctrl-C stops all three. `make down` stops Postgres and keeps the volume. `make help` lists every
target; the Makefile is the single definition of each command.

> The seed and some plots reach the live price vendor over the network.

## Tests

```bash
make check         # the full gate: check-api + check-web
make check-api     # ruff format --check, ruff check, mypy, lint-imports, alembic check,
                   # then pytest over backend/tests/{unit,integration,api}
make check-web     # frontend gate: tsc --noEmit, eslint, prettier --check, vitest, vite build
make test          # backend suite only (cd backend && uv run pytest -q)
make test-web      # frontend component suite only (vitest)
```

`check-web` runs `npm run check` in `frontend/`, which wraps the real work in
`scripts/with-lock.sh` so concurrent heavy runs queue instead of exhausting memory. Integration
tests use `testcontainers`, so Docker must be available.

End-to-end (Playwright, `frontend/tests/e2e/`) is deliberately **not** part of `make check-web`: it
drives a real backend, worker and database. Install it once with
`npm install -D @playwright/test && npx playwright install`, start the dev server yourself
(`npm run dev` — the config has no `webServer` block on purpose), then run `npm run e2e` from
`frontend/`.

## Layout

```
backend/     FastAPI app (app/{routers,services,domain,repositories,models,config,constants}),
             app/main.py (API) and app/worker.py (job worker), Alembic migrations, tests
frontend/    React 19 + Vite UI (src/{pages,components,hooks,services,constants,types})
infra/       Postgres init
scripts/     with-lock.sh, used by the frontend gate
```

Every pluggable entity — exchange, price vendor, indicator, model family, label builder, cost model,
position sizer, metric, job type and more — sits behind an abstraction plus a registry, so adding a
member is a new file and one registration line. [CONTRIBUTING.md](CONTRIBUTING.md) and the guides in
[docs/contributing/](docs/contributing/) — [adding an indicator](docs/contributing/adding-an-indicator.md),
[adding a learner](docs/contributing/adding-a-learner.md), [adding a platform
feature](docs/contributing/adding-a-platform-feature.md) — walk through the exact steps;
`make check-api` enforces the layering with `lint-imports`.

## Docs

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to set up, what the gate checks, and how to propose a
change.

## Licence

Released under the MIT Licence — see [LICENSE](LICENSE).
