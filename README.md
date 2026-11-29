# Quant Research & Backtesting Platform

A local, single-user platform for researching and backtesting NSE cash-equity
strategies on daily bars. Phase 1 covers research and backtesting; paper and
live trading come later. The full design is in [`spec/`](spec/README.md), which
is the source of truth for every component, table and error code.

Two kinds of strategy are supported: manual rule trees over built-in
indicators, and ML strategies over one of four learner families (linear
regression, decision tree, random forest, Q-learning). Each ML strategy
version declares its features, its training period and its validation period;
the platform searches that family's hyperparameters over the validation
period, recommends a combination, and fits the artifact only after the user
confirms one.

## Two warnings

- **There is no authentication.** Every endpoint is open to whoever can reach
  the port. This is deliberate: the platform is local-only.
- **Keep `QP_API_HOST` on loopback (`127.0.0.1`).** Binding to `0.0.0.0` on a
  shared network exposes an unauthenticated API with your research in it.

## Project structure

```
quant-platform/
  spec/                     the Phase 1 specification; read spec/README.md first
  docker-compose.yml        Postgres 16 only; the API, worker and web run from source
  infra/postgres/init.sql   database, role and pgcrypto; no tables (those are migrations)
  Makefile                  db, migrate, api, worker, web, test, check, fmt, seed
  backend/
    app/
      main.py               FastAPI application factory
      worker.py             job worker entry point
      config/               settings, engine and session, logging, tracing
      constants/            errors, market, indicators, learners, search, simulation, jobs
      exceptions/           DomainError
      exception_handlers/    the one place an exception becomes a response
      models/{orm,api}/     SQLAlchemy models and Pydantic request/response models
      repositories/         data access behind abstract interfaces
      services/             business logic and orchestration
      domain/               pure numerical code: indicators, learners, simulation, metrics
      routers/              HTTP layer: parse, validate, delegate
    migrations/             Alembic revisions 0001..0005
    tests/{unit,integration,api}/
  frontend/                 React 19 + TypeScript + Vite (Phase 1, after the backend)
```

Layering is enforced by `import-linter`: `routers → services → repositories →
models`, and `domain/` imports pandas and numpy but never SQLAlchemy, FastAPI,
a repository or a service.

## Install and run

Five commands, in this order:

1. `make db` — starts Postgres and runs `infra/postgres/init.sql`.
2. `cd backend && uv sync --extra dev` — installs the backend (Python 3.12).
3. `make migrate` — applies every Alembic revision and seeds the NSE exchange row.
4. `make api` and `make worker`, in separate shells.
5. `cd frontend && npm install && npm run dev`.

Copy `.env.example` to `.env` first if you want to change any default; every
setting is read with the `QP_` prefix.

`GET /health` returning `200` with `alembic_head` equal to the repository's head
revision is the install's acceptance signal.

`make seed` syncs the trading calendar and one symbol over a short range, so a
fresh clone has something to backtest.

## Test and check

```
make test     # the backend suite
make check    # format, lint, mypy --strict, import-linter, tests: the gate
make fmt      # format and auto-fix
```

Integration tests start a real Postgres with `testcontainers`; the database is
never mocked to test a constraint or a query. Tests that reach the price vendor
are marked `network` and are deselected by default with `-m "not network"`.
