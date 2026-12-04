# Adding a platform feature

This is the guide for a change that is **not** a new plug-in member: a new endpoint, a new
column, a new screen, a new setting, a change to how a job is assembled. If what you are adding
is a new indicator or a new model family, stop here and read the narrower guide instead — those
are one file plus one registration line and nothing else:

- [Adding an indicator](adding-an-indicator.md)
- [Adding a learner](adding-a-learner.md)

Dev setup, the gate, the test-coverage rule and what a pull request is expected to carry live in
[CONTRIBUTING.md](../../CONTRIBUTING.md). This guide only covers the shape of a broader change.

Before you write anything, read the code that owns the behaviour you are changing. The import
contracts in `backend/pyproject.toml` under `[tool.importlinter]` state the layering the change
has to respect, and the registry modules under `backend/app/domain/` state what is pluggable;
between them they explain *why* most of the rules below exist.

---

## 1. The layering

`backend/app/` is layered, and the layering is **mechanically enforced** — `lint-imports`
(`import-linter`) runs inside `make check-api` against the contracts declared in
`backend/pyproject.toml` under `[tool.importlinter]`. The contracts are:

| Contract | What it means for you |
|---|---|
| `app.routers` → `app.services` → `app.repositories` → `app.models` | An outer layer may import an inner one. Never the reverse. |
| `app.domain` may not import `sqlalchemy`, `fastapi`, `app.repositories`, `app.services`, `app.routers`, `app.models.orm`, `app.config` | The domain is pure. No ORM, no HTTP, no settings object. |
| Only the exchange adapter may import `app.constants.exchanges` | No venue knowledge leaks into services, repositories, routers or any other domain package. |
| `app.constants` and `app.exceptions` import nothing from `app` | They sit under everything. |

The directories, as they actually exist:

```
backend/app/
  routers/        HTTP only: paths, dependency annotations, pagination, delegate
  services/       orchestration and business logic
  domain/         pure logic, per area (indicators, learners, labeling, strategies,
                  simulation, metrics, search, export, exchanges, market)
  repositories/   data access behind an ABC; Postgres implementations alongside
  models/api/     Pydantic wire models (request and response)
  models/orm/     SQLAlchemy tables
  config/          settings, database engine, logging, tracing
  constants/      errors, endpoints, and the per-domain constant tables
  exceptions/     one DomainError subclass per file
  exception_handlers/  the single exception-to-response mapping
  dependencies.py the composition root
  main.py         the FastAPI app factory
  worker.py       the job worker process entry point
```

Two things that are easy to get wrong:

- A **service may not import a router.** Pagination is an HTTP concern: a service returns rows,
  the router wraps them in `Page`. See the docstring on `SymbolListService.list_rows`.
- A **registry key is never branched on in a service or a router.** The AST check in
  `backend/tests/unit/test_no_entity_branching.py` fails the build on any `==`, `!=`, `in`,
  `not in` or `match` comparing an identifier ending in `_key` (plus `kind`, `job_type`,
  `timeframe`) against a string literal. The branch belongs in the registry.

### An end-to-end trace: the Tickers table

Follow this one before adding your own vertical slice. Every file named here exists.

1. **Wire model** — `backend/app/models/api/symbol_summary_response.py` declares
   `SymbolSummaryResponse`, with `from_record(...)` building a row from the pieces.
2. **Repositories** — `backend/app/repositories/symbol_repository.py` and `bar_repository.py`
   are the abstractions; `postgres_symbol_repository.py` and `postgres_daily_bar_repository.py`
   implement them.
3. **Service** — `backend/app/services/symbol_list_service.py` holds `SymbolListService`,
   which takes both repositories in its constructor and assembles the page's rows from three
   reads (symbol columns, stored bar coverage, strategy reference counts).
4. **Composition root** — `backend/app/dependencies.py` constructs it:
   `symbol_list_service=SymbolListService(symbol_repository, bar_repository)`, and declares the
   field on the container dataclass.
5. **Provider** — `backend/app/routers/providers.py` declares the field on its `Protocol` and
   exposes `get_symbol_list_service(container)`. Routers depend on this `Protocol`, never on
   `app/dependencies.py`, because that module imports the exchange adapter's venue constants.
6. **Router** — `backend/app/routers/symbols_router.py` declares
   `InjectedListing = Annotated[SymbolListService, Depends(get_symbol_list_service)]`, decorates
   with the path constant `SYMBOLS` from `app/constants/endpoints.py`, and returns
   `paginate(...)`.
7. **App registration** — `backend/app/main.py` lists the router module in `API_ROUTERS` and
   includes it under `API_PREFIX`.
8. **Frontend path** — `frontend/src/constants/endpoints.ts` mirrors the backend file
   (`symbols: '/symbols'`).
9. **Frontend service** — `frontend/src/services/symbol-service.ts` is the only place that
   issues the request, through `api-client.ts`.
10. **Frontend hook** — `frontend/src/hooks/use-symbols.ts` holds `useSymbols` /
    `useResolveSymbol` (React Query; mutations invalidate rather than hand-patching the cache).
11. **Screen** — `frontend/src/pages/tickers-page.tsx` renders it, with strings from
    `frontend/src/constants/copy.ts`.

A new endpoint touches steps 1–11 in that order. Adding a router module means adding it to
`API_ROUTERS` in `main.py`; a new injected collaborator means **three** edits — the container
dataclass field in `dependencies.py`, the `Protocol` field plus provider function in
`providers.py`, and the `Annotated[...]` alias in the router.

---

## 2. Constants: no inline literals, and no duplicated defaults

### Backend constants

Every HTTP path lives in `backend/app/constants/endpoints.py` — a router names a constant, never
a path literal in a decorator. Every error code and message lives in
`backend/app/constants/errors.py`. Everything else that is reused or meaningful lives in the
per-domain file next to them (`simulation.py`, `market.py`, `jobs.py`, `learners.py`,
`metrics.py`, `periods.py`, `search.py`, `indicators.py`, `labeling.py`, `strategies.py`,
`export.py`, `trade_activity.py`, `price_adjustment.py`, `log_events.py`, `migrations.py`).

### Settings

Runtime configuration is `Settings` in `backend/app/config/settings.py`: a
`pydantic_settings.BaseSettings` with `env_prefix = "QP_"`, reading the process environment or
`.env`, and `frozen=True`. A new setting means:

1. A field on `Settings`, with its default **and** its validation bounds (`Field(default=..., ge=...)`).
   If the default is itself a domain constant, import it from `app/constants/` rather than
   writing the number twice — `purge_trading_days` does this.
2. A documented line in `.env.example` (`QP_...`), which is committed; `.env` is git-ignored.
3. Reach it through the injected `Settings`. No component holds an inline default of its own,
   and nothing calls `get_settings()` deep in a service.

Alembic reads the same setting: `backend/migrations/env.py` takes the URL from `Settings`, not
from `alembic.ini`.

### A default must never be re-declared in TypeScript

This is the rule most likely to be broken by accident. `backend/app/services/config_default_reader.py`
exposes `read_scalar_defaults(model)`, which reads a Pydantic config model's own fields and
returns the scalar default of every optional one. `backend/app/routers/catalog_router.py` calls
it in the `extra_fields` of the strategy-kinds catalog route and publishes the result as
`config_defaults` on each entry. The frontend consumes that: `frontend/src/hooks/use-ml-draft.ts`
reads the `config_defaults` extra and seeds the ML builder's draft from it
(`frontend/src/pages/ml-builder-page.tsx` passes it down as `configDefaults`).

So: **if you add a field with a default to a config model, you add nothing to the frontend.**
The default travels over the catalog. Writing the same number into a file under
`frontend/src/constants/` creates a second copy, and the copy wins silently because the screen
always sends the field.

Three caveats, from the reader's own rules:

- Only a **scalar** default is published (`bool`, `int`, `float`, `str`). A required field has no
  default; a nested or factory-built default is not published.
- The default must be declared on the field. Computing it elsewhere puts it out of reach.
- Values that are genuinely not defaults — enumerations of keys the backend owns, split presets
  and the like — are *mirrored* in `frontend/src/constants/config.ts` with a comment saying so,
  because they carry no behaviour and there is no catalog to read them from. Mirroring is the
  documented exception, not the norm; prefer the catalog whenever one exists.

---

## 3. Exceptions

One pattern, no exceptions to it:

- `DomainError` (`backend/app/exceptions/domain_error.py`) is the only exception type the
  codebase raises for an anticipated failure.
- A named subclass is **one file, one class, and nothing but a `code` class attribute**. See any
  of the ~110 files in `backend/app/exceptions/`.
- The code is a `Final` constant in `backend/app/constants/errors.py`. The message comes from
  `ERROR_MESSAGES` and the HTTP status from `ERROR_HTTP_STATUS` in that same file. **No message
  literal and no status code appears at a raise site.**
- A raise site passes `http_status=` only for the one documented case: an unknown registry key is
  `404` when it arrived as a path identifier and `422` when it arrived in a body or query string.
- `details=` carries the machine-readable context for the client.

Conversion to a response happens in exactly one place,
`backend/app/exception_handlers/domain_error_handler.py`, registered on the app in
`backend/app/main.py` (`handle_domain_error`, `handle_validation_error`,
`handle_request_validation_error`, `handle_unexpected_error`). Do not add a `try/except` that
builds a `JSONResponse`. Client errors are logged at warning, server errors at error with the
traceback, and the traceback never reaches the body.

So adding a failure mode is: a code constant + its message + its status in `errors.py`, one new
file in `exceptions/`, and the raise.

---

## 4. Database changes

Schema changes are Alembic revisions only. No `create_all()`, no ad-hoc DDL, no hand-editing.

Revisions live in `backend/migrations/versions/` and are numbered sequentially with a slug —
`0001_core_market_data.py` … `0010_run_simulation_config.py` — which matches the
`file_template = %%(rev)s_%%(slug)s` in `backend/alembic.ini`. Supply the id explicitly so you
get the next number rather than a random hash. From `backend/`:

```bash
uv run alembic revision --rev-id 0011_my_change -m "my change"   # create the script
uv run alembic revision --autogenerate --rev-id 0011_my_change -m "my change"  # or let it diff the ORM metadata
uv run alembic upgrade head        # apply (make migrate does this from the root)
uv run alembic downgrade -1        # and prove the downgrade works
uv run alembic check               # ORM metadata matches the migrations; part of the gate
```

`--autogenerate` works because `backend/migrations/env.py` sets
`target_metadata = Base.metadata` from `app/models/orm` and configures `compare_type=True`. It
produces a draft, not a finished revision: read it, and keep one logical change per revision.

Three project-specific requirements:

1. **Write a real `downgrade()`.** Round-tripping on a database that already holds rows is
   covered by `backend/tests/integration/test_migrations.py`.
2. **Bump `ALEMBIC_HEAD_REVISION` in `backend/app/constants/migrations.py`** to your new
   revision id. `GET /health` compares the database's `alembic_version` against that constant and
   answers `ERR_MIGRATION_PENDING` when they differ; the API suite asserts the constant against
   the real scripts, so a stale value fails the gate.
3. **A new column also needs the ORM model** under `backend/app/models/orm/`, or `alembic check`
   will report the drift.

Revision 0010 is a good model to read: its docstring says what the column is for, why it exists,
and why it is one `jsonb` column rather than six typed ones. Constants for the
table and column name sit at module level rather than being repeated as literals.

---

## 5. Frontend

```
frontend/src/
  pages/        one screen per file
  components/   presentation only
  hooks/        state and logic (React Query lives here, not in components)
  services/     every HTTP call, through services/api-client.ts
  constants/    endpoints, routes, copy, config, formats, query keys
  types/        shared types; types/api.ts is generated
  styles/       wireframe.css (delivered) and app.css
```

The split is the rule, not a suggestion: no `fetch` and no business logic inside a component, no
endpoint string at a call site. Hooks are named `useVerbNoun`.

**All user-facing strings live in `frontend/src/constants/copy*.ts`** — `copy.ts` plus the
per-area files `copy-builder.ts`, `copy-gate.ts`, `copy-indicators.ts`, `copy-ml.ts`,
`copy-plot.ts`, `copy-runs.ts`, `copy-system.ts`. They are grouped by screen, and a string that
interpolates is a function in that file, not a template literal in JSX. The prose is the locked
wireframes' own; changing it is a design change, not a code change.

`frontend/src/types/api.ts` is **generated** from the running API's OpenAPI document
(`make api-types`, i.e. `npm run api-types`). It needs the API already listening on
`127.0.0.1:8000` — start it yourself; the command does not start one for you. Do not hand-edit
the file.

### `frontend/src/styles/wireframe.css` must not be modified

It is the delivered design, and it stays byte-for-byte. Anything the design did not declare goes
in `frontend/src/styles/app.css`, which exists exactly for that. Values only the render knows —
a bar's width, a series' colour — stay inline on the element.

---

## 6. Tests for a platform feature

The general coverage rule is in [CONTRIBUTING.md](../../CONTRIBUTING.md). What is specific here
is **which layers a feature has to be tested at**: all of the ones it touches.

| What you changed | Where the test goes |
|---|---|
| Pure logic under `app/domain/` | `backend/tests/unit/` |
| A service, with repositories faked | `backend/tests/unit/` — fakes and recorders live in `backend/tests/support/` |
| A repository, a constraint, a migration, a query | `backend/tests/integration/` — against real Postgres |
| An endpoint's contract: status, body shape, error code | `backend/tests/api/` |
| A component, a hook, a screen | `frontend/src/test/{components,hooks,pages,constants}/` |
| A whole user flow across API, worker and UI | `frontend/tests/e2e/` |

Postgres is **never mocked**. `backend/tests/conftest.py` starts one `testcontainers`
`postgres:16-alpine` container per session, named from `TEST_NAMESPACE` so parallel suites do not
share state, and runs the migrations into it. External HTTP (the price vendor) is stubbed at the
client boundary — see `backend/tests/support/fake_price_source.py` and the recorded responses in
`backend/tests/fixtures/`.

A schema change needs, at minimum: the migration round-trip, and a test that the database
rejects a row violating each new `CHECK`, `UNIQUE` or foreign key.

### Commands

```bash
make check-api   # backend gate: ruff format --check, ruff check, mypy app,
                 # lint-imports, alembic check, pytest tests/unit tests/integration tests/api
make check-web   # frontend gate: npm run check
make check       # both halves
make test        # backend suite only (pytest -q)
make test-web    # frontend component suite only (vitest run)
make fmt         # ruff format + ruff check --fix
make fmt-web     # prettier --write src
```

`make check-web` runs `npm run check`, which is `../scripts/with-lock.sh npm run check:raw` —
the lock serializes the heavy toolchain steps (type-check, lint, build, test) so concurrent
callers queue instead of piling up and exhausting memory. `npm run check:raw` is the unwrapped
sequence (`types`, `lint`, `format`, `test`, `vite build`); run the wrapped one unless you know
why you want otherwise. `QUANT_LOCK_TIMEOUT_SECONDS` controls how long it queues.

The Playwright suite is **not** part of `make check-web`, because it runs against a real backend,
a real worker and a real database. Run it yourself:

```bash
# in one shell, from frontend/, started by you and visible to you
npm run dev
# in another, from frontend/
npm run e2e
```

Specs live in `frontend/tests/e2e/`. `frontend/playwright.config.ts` deliberately has **no
`webServer` block**: a server Playwright starts is a server nobody owns, and detached `npm run
dev` processes have previously outlived their session and eaten the machine's memory. If the port
is not listening, the first navigation fails with a connection refusal naming the base URL —
that loud failure is the intended behaviour. One worker, 300-second per-test timeout, because
each case waits on a real backtest.

---

## 7. Before you open the pull request

- `make check` is green.
- `lint-imports` is green — your change respects the layering, and nothing branches on a
  registry key.
- No path, message, status code or magic number was written as a literal at a use site.
- No backend default was re-declared in TypeScript.
- `wireframe.css` is untouched.
- No user-facing string is inline in JSX.
- A schema change carries a working `downgrade()` and a bumped `ALEMBIC_HEAD_REVISION`.
- If your change alters intent rather than just implementation, say so in the PR, and update the
  docstrings and contributor guides that describe the behaviour.
