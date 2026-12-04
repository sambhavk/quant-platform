# Contributing

Thanks for considering a contribution. This file is the hub: it covers setup, the gate every
change has to pass, the test-coverage rule, and what a pull request is expected to carry. The
step-by-step detail for each kind of change lives in three sibling guides.

## Which guide do I need?

| You are adding | Read |
| --- | --- |
| A new indicator (a function over bars, exposed in the catalog) | [docs/contributing/adding-an-indicator.md](docs/contributing/adding-an-indicator.md) |
| A new model family / learner (a fifth alongside linear regression, decision tree, random forest, Q-learning) | [docs/contributing/adding-a-learner.md](docs/contributing/adding-a-learner.md) |
| Anything else — an endpoint, a service, a column and migration, a setting, a screen | [docs/contributing/adding-a-platform-feature.md](docs/contributing/adding-a-platform-feature.md) |

The first two are the narrow paths: a new file plus a registration line. The third owns the
router / service / domain / repository layering and its `import-linter` contracts, the constants
discipline, `DomainError` conventions, Alembic mechanics and the frontend conventions. Do not
duplicate their content here; read them.

## Dev setup

The [README quickstart](README.md#quickstart) is the setup: `cp .env.example .env` then `make up`.
`make up` runs `make tools` first (it fails early if `docker`, `uv` or `npm` is missing), then
install, Postgres, Alembic migrations and the seed, and finally runs the API, the job worker and
the Vite dev server together. Ctrl-C stops the three; `make down` stops Postgres and keeps the
volume.

Beyond running the app, as a contributor you want to know:

- `make help` lists every target. The `Makefile` is the single definition of every command — if a
  command is not in it, it is not part of the workflow.
- Integration tests use `testcontainers`, so Docker has to be available even when you are not
  running the app.
- The seed and some plots reach the live Yahoo Finance endpoint. `QP_SKIP_SEED=1 make up` leaves
  the seed step out.
- Every application setting uses the `QP_` prefix and is read by
  `backend/app/config/settings.py`. `.env` is git-ignored; add new keys to `.env.example`.
- `make api-types` regenerates `frontend/src/types/api.ts` from the running API's OpenAPI
  document, so it needs the API up on `127.0.0.1:8000`.

## The gate

```bash
make check       # check-api + check-web — both halves must pass before a PR
```

`make check-api` runs, in `backend/`:

```
uv run ruff format --check .     # formatting
uv run ruff check .              # lint
uv run mypy app                  # types
uv run lint-imports              # layering contracts
uv run alembic check             # no model change without a migration
uv run pytest tests/unit tests/integration tests/api -q
```

`make check-web` runs `npm run check` in `frontend/`, which is
`scripts/with-lock.sh npm run check:raw` — the lock serializes heavy runs so two concurrent gates
queue instead of exhausting memory. `check:raw` is `tsc --noEmit`, `eslint .`,
`prettier --check src`, `vitest run`, then `vite build`.

Auto-fix before you push: `make fmt` (backend `ruff format` + `ruff check --fix`) and
`make fmt-web` (`prettier --write src`).

## Tests are not optional

**A contribution without tests is not accepted.** Not "preferred with tests" — a change to
behaviour arrives with tests that would fail without it, or it does not get merged. This is the
one rule this project is strict about, because almost every bug class here is silent: a wrong
metric, a look-ahead leak or a mis-adjusted bar produces a plausible number rather than an error.

Where tests live:

| Suite | Path | Run it |
| --- | --- | --- |
| Backend unit — pure functions, domain logic, no DB | `backend/tests/unit/` | `make test` (whole backend suite) |
| Backend integration — real Postgres via `testcontainers`, repositories, migrations | `backend/tests/integration/` | `make test` |
| Backend API — FastAPI routes through the test client | `backend/tests/api/` | `make test` |
| Frontend component — vitest + jsdom, `src/**/*.test.{ts,tsx}` | `frontend/src/test/` | `make test-web` |
| End-to-end — Playwright | `frontend/tests/e2e/` | `npm run e2e` in `frontend/` |

Notes:

- `make test` is `cd backend && uv run pytest -q`; `make test-web` is `npm test` (`vitest run`).
- Playwright is **not** part of `make check-web` and its config has no `webServer` block on
  purpose, so the app must already be running — start it yourself with `make up` before
  `npm run e2e`. Install the browsers once with `npx playwright install`. Automated agents never
  start the app; they use an already-running one or fail loudly.
- `npm run e2e` is also wrapped in `scripts/with-lock.sh`.

What to write, per kind of change — one line each, detail in the guide:

- **Indicator** — a unit test with hand-computed expected values, not values captured from your
  own implementation. See the indicator guide.
- **Learner** — fit and query, plus a serialise-and-restore round trip through the artifact
  path. See the learner guide.
- **Platform feature** — a test at every layer the change touches: domain, repository, service,
  route, and the screen if there is one. See the platform-feature guide.

### A known gap worth closing

There is no shift-invariance test for indicators. Nothing in the current suite would catch an
indicator that peeks at a future bar — a leaking implementation passes everything. If you want a
high-value contribution that is not a feature, this is it. The gap and what a fix would look like
are described in
[docs/contributing/adding-an-indicator.md](docs/contributing/adding-an-indicator.md#known-gap-no-shift-invariance-test).

## Pull requests

There is no CI, no CLA, no DCO and no issue template in this repo — the gate is something you run
locally, so the honesty of your PR description is what reviewers go on.

- **One concern per PR.** A behaviour change and a refactor of the code around it are two PRs.
- **`make check` passes**, both halves. Say in the description that you ran it.
- **Tests are included**, per the rule above.
- **Describe it honestly**: what changed, what you did not cover, what you are unsure about, and
  any number that moved. If a metric or backtest result changes, say so explicitly — a silent
  change in output is the worst kind of change here.

## Licence

This project is released under the MIT Licence — see [LICENSE](LICENSE). By contributing, you
agree that your contributions are licensed under the same MIT terms.
