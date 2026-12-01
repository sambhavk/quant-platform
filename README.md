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
                            (git-ignored: it is the local reference this platform
                            was generated from, not part of the shipped tree)
  docker-compose.yml        Postgres 16 only; the API, worker and web run from source
  infra/postgres/init.sql   database, role and pgcrypto; no tables (those are migrations)
  Makefile                  every command there is; `make up` is the only one a
                            first install needs, and `make help` lists the rest
  runtime/                  everything the platform writes: models/, exports/
                            (git-ignored, and at the repository root so it is easy to find)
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
    migrations/             Alembic revisions 0001..0010
    tests/{unit,integration,api}/
  frontend/                 React 19 + TypeScript + Vite
    src/
      app.tsx               the router: one route per screen
      pages/                one file per screen, no API calls of its own
      components/           presentation only, including the four shared states
      hooks/                screen state and every react-query call
      services/             one function per endpoint, all through api-client.ts
      constants/            endpoints, routes, copy, formats, config
      types/                api.ts (generated), domain.ts, strategy-config.ts
      test/                 component tests, mirroring pages/ and components/
      styles/wireframe.css  the locked design's stylesheet
    tests/e2e/              Playwright, run by hand against a live backend
```

Layering is enforced by `import-linter`: `routers → services → repositories →
models`, and `domain/` imports pandas and numpy but never SQLAlchemy, FastAPI,
a repository or a service.

## Install and run

One command:

```
make up
```

It needs `docker`, `uv` and `npm` on `PATH`, and refuses to start naming the one
that is missing. Then it runs, in order: `install` (only when `pyproject.toml`
or `package.json` is newer than what was installed from it), `db` (Postgres up,
then waits up to 60 s for `pg_isready`), `migrate`, and `seed` with
`--only-when-empty`, which does nothing once any bar is stored. It prints the
app and health URLs, then runs `api`, `worker` and `web` together with
`make -j3` until `Ctrl-C`, which stops all three.

Every step is idempotent, so a second `make up` only starts the processes.
`QP_SKIP_SEED=1 make up` leaves out the seed, which is the one step that reaches
the network. `make down` stops Postgres, keeping the volume.

There is no start script: the Makefile's own recipes are the single definition of
every command, and `make up` reaches them through make. So `make db` and the
database step of `make up` cannot drift apart, and each step is still runnable on
its own — `make db`, `make migrate`, `make seed`, `make api`, `make worker`,
`make web` — for running one process under a debugger. `make help` lists
everything.

## Debugging the backend

`make up` is for running, not for debugging: the three processes share one
terminal, so nothing there can own stdin for a `pdb` prompt. Debug the backend
on its own terminal instead.

```
make db                 # terminal 1, once
make web                # terminal 2, the dev server
make api                # terminal 3, the process you are debugging
make worker             # terminal 4, if the code you want is in a job
```

`make api` and `make worker` have their own tty, so a `breakpoint()` in the
code stops right there and you get a prompt - no setup, nothing to attach.
That is the whole reason the per-process targets exist (D-2).

In VS Code, `.vscode/launch.json` holds one entry per checkout, each a
compound that launches both processes: **main: API + worker**, and one named
after each worktree. Select it in the Run and Debug panel and press F5; `stopAll`
means stopping either half stops both, so a run is never left half up. Both
halves are launches rather than attaches, so a breakpoint on a startup path is
reached without anything to connect to first. **Backend: this test file** debugs
the test under the cursor. The file is git-ignored, so it is yours to edit.

A compound per checkout, rather than a configuration per process, because the
two processes are halves of one stack: a request handler is the API, and
anything inside a backtest, a fit or a search is the worker, so a session that
can only break in one of them breaks in the wrong one half the time. The worker
half pins `QP_WORKER_CONCURRENCY=1`: above one, workers run on threads, and
stepping through a job is only legible on the main thread.

Every compound binds the API to 8000, so one checkout is debuggable at a time.
That is deliberate - the second to start fails on the port rather than running
behind a dev server proxying to the first.

Four things those configurations get right and a hand-written one easily does
not. The module-level app instance is `application`, not `app`, so the uvicorn
target is `app.main:application`. The module path is `app.main`, never
`backend.app.main`: `app` is the installed package, and reaching it through
`backend.` builds a second copy of every module from the same files - two
`Settings` classes, two settings caches, two registries. `--reload` is left off,
because the reloader runs the app in a child process and a breakpoint can be hit
where the debugger is not attached. And each entry names both the working
directory and the interpreter of its own checkout.

That last one is the whole trick to debugging a worktree, and it fails quietly
if you get it half right. The working directory decides where `.env` and the
relative settings (`runtime/models`, `runtime/exports`) resolve from. The
interpreter decides where `import app` resolves from: each `backend/.venv` holds
an editable install pinned by absolute path to the backend it was created in, so
a `cwd` pointed at a worktree with the main checkout's interpreter debugs
main-checkout code while looking like it does not. A worktree therefore needs its
own virtualenv - `cd <worktree> && make install` - before it can be debugged, and
its configuration must name that interpreter. Because the two checkouts share one
Postgres, a worktree's entry also names `QP_MODEL_ARTIFACT_DIR` and
`QP_EXPORT_TEMP_DIR` absolutely against the main checkout, so a model fitted from
the worktree lands where the rows in that database say it is.

Opening the worktree as its own VS Code window is the other way to do it: every
`${workspaceFolder}` then points there and the main entry works unchanged.

Two things to know about running three processes under one make. The output of
the three is interleaved and unlabelled, so `make up 2>&1 | tee runtime/up.log`
is worth it if you want to read it back. And if one process dies, make waits on
the other two rather than stopping them: the stack stays half up, which the UI
reports as "api unreachable" rather than hiding. `Ctrl-C` prints make's own
`*** Interrupt` lines on the way out; nothing is wrong.

Copy `.env.example` to `.env` first if you want to change any default; every
setting is read with the `QP_` prefix. Model artifacts and CSV scratch go under
`runtime/` at the repository root (`QP_MODEL_ARTIFACT_DIR`,
`QP_EXPORT_TEMP_DIR`), so everything the platform writes is in one place next to
the code rather than hidden elsewhere on the machine.

`GET /health` returning `200` with `alembic_head` equal to the repository's head
revision is the install's acceptance signal.

## Bars arrive when you ask for them

You never have to fetch history before doing something with it. A plot, a
backtest or a fit that names a span the database does not hold fetches that
span first, keeps it, and carries on; nothing stops because a year was never
downloaded. The trading calendar grows the same way, including far enough back
to cover an indicator's warmup.

A fetch never leaves a symbol's history in pieces. Asking for 2025 while the
database holds 2023 does not fetch 2025 on its own: the fetch starts at the
last session already stored, so the two spans join. The same applies backwards,
and to the calendar itself - a sync re-asks for the whole span it already
reaches over, because a hole in the calendar is invisible (those dates read as
a long holiday) and every bar fetch aligns to the sessions the calendar holds,
so the bars would inherit the hole.

The cost is that a read can block on the vendor for a second or two the first
time a span is asked for. `QP_AUTO_FETCH_MISSING_BARS=false` turns it off, which
leaves only the explicit sync jobs reaching the vendor - what an offline session
wants, and what the test suites use so that no assertion depends on the network.
The explicit `POST /api/market-data/sync` still exists for fetching a whole
universe in the background.

`make seed` syncs the trading calendar, one symbol and the `^NSEI` benchmark
over 2022-01-03 to 2023-06-30, so a fresh clone has something to backtest. The
range is a year and a half rather than the six months a backtest needs: an
indicator's warmup is trimmed from the front of whatever it reads, and every
run values a benchmark buy-and-hold over its own sessions, so a seed without
either leaves bars nothing can be run against.

`make worker` starts `WORKER_CONCURRENCY` workers in one process. One runs on
the main thread, where `JOB_TIMEOUT_SECONDS` can be enforced with a signal even
inside a tight numerical loop; asking for more puts the rest on threads, where
the progress reporter's deadline is the limit instead. `SIGINT` and `SIGTERM`
ask each worker to stop after the job it holds, so a shutdown never leaves a
half-written run behind. The process checks every stored plugin key against its
registry before its first claim and refuses to start on a gap.

## The frontend

Twelve screens, one per route, over the same API a script would use. The left
rail lists eleven of them: the ticker plot is a view of one ticker, opened by
that ticker's Plot button, so a rail entry for it could only have led to a
screen asking which ticker you meant. Every
data-driven region renders one of four states - loading, empty, error with its
`error_code`, success - through a single `AsyncSection`, so a screen cannot
forget one.

### The ticker plot

The plot stacks panes that share one time scale: candles and volume on top,
then one pane per oscillator, the way a price terminal reads. Moving the
pointer draws a crosshair through all of them at once, and each pane says what
it is worth at that session in its own top-left corner - the price pane its
open, high, low, close and volume, every other pane its indicator's value.

This is the one screen that uses a charting library,
[Lightweight Charts](https://github.com/tradingview/lightweight-charts)
(Apache 2.0, about 60 kB gzipped). Candles, a volume histogram, resizable
panes on a shared scale and a magnet crosshair are its subject rather than
ours; an equity curve is a line, so the rest of the platform keeps the
design's own inline SVG chart. A canvas has nothing a screen reader can walk,
so the plot carries `role="img"` with a sentence and the same figures follow
in a visually-hidden table - no chart here is chart-only.

`src/types/api.ts` is generated from the backend's own OpenAPI document with
`make api-types` (the API must be running). Nothing in `src/` hand-writes a
response shape, so a field that changes server-side breaks the frontend build
rather than a screen at runtime.

Every dropdown that offers an implementation - cost models, position sizers,
learners, label builders, rule operators, benchmark policies - reads
`GET /api/catalog/<registry>`, and parameter controls are built from the
parameters each entry declares. Registering an implementation on the backend
makes it selectable with no frontend change.

## Test and check

```
make test       # the backend suite
make test-web   # the frontend component suite
make check      # the gate: both halves must pass
make check-api  # ruff, mypy --strict, import-linter, alembic check, pytest
make check-web  # tsc --noEmit, eslint, prettier, vitest, vite build
make fmt        # format and auto-fix the backend
make fmt-web    # format the frontend
```

The end-to-end spec in `frontend/tests/e2e/` is deliberately outside
`make check-web`: it needs the API, the worker, seeded bars and a browser
install, so the gate stays runnable on a clean clone. Run it with
`cd frontend && npx playwright install chromium && npx playwright test` once
`make up` has the stack running. It
drives the real worker, so its per-test limit is the job's rather than
Playwright's default, and it names each strategy after the moment it ran so the
suite is re-runnable against a database it has already written to.

Integration tests start a real Postgres with `testcontainers`; the database is
never mocked to test a constraint or a query. Tests that reach the price vendor
are marked `network` and are deselected by default with `-m "not network"`.
