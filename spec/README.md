# Quant Research & Backtesting Platform — Phase 1 Specification

| Field | Value |
|---|---|
| Status | Ready to implement — no blocking open question ([12](12-rollout-risks-open-questions.md) §S-21) |
| Date | 2026-11-29 |
| Version | 1.3.0 |
| Scope | Research and backtesting only. The product path is research → backtest → paper → live; Phase 1 is the first two. |
| Target repository | `/Users/sambhavkhajanchi/srccode/quant-platform` (monorepo: `backend/`, `frontend/`, `infra/`) |
| Stack | Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic + Postgres 16; React 19 + TypeScript + Vite; local-only, no authentication |
| Market | NSE cash equities, daily bars, Yahoo Finance as the price vendor |

## Documents

| # | Document | What is in it |
|---|---|---|
| 00 | [Overview, requirements, architecture, decisions](00-overview.md) | S-1 summary, S-2 requirements `R-1`…`R-21` with the traceability table, S-3 assumptions, S-4 architecture and repository layout, S-5 design decisions `D-1`…`D-17` |
| 01 | [Extension points](01-extensibility.md) | S-24 — every pluggable entity, its abstraction, its registry, and the exact steps to add a member. Read this before adding an exchange, indicator, model, cost model, metric or job type |
| 02 | [Infrastructure, configuration, constants](02-infra-and-config.md) | S-11 — docker-compose, Makefile, dependencies, every environment setting and every constants module |
| 03 | [Data model and migrations](03-data-model.md) | S-7 — fourteen tables with columns, constraints, indexes, `ON DELETE` rules, and the five Alembic revisions |
| 04 | [Backend: exchanges, market data, persistence](04-backend-market-data.md) | S-6.0 exchange adapter, S-6.1 bootstrap, S-6.2 price vendor, S-6.3 calendar and sync, S-6.4 bar repository |
| 05 | [Backend: indicators, learners, labeling, parameters](05-backend-research.md) | S-6.5 indicators, S-6.6 the four model families, S-6.7 labeling and discretization, S-6.8 parameter resolution, S-6.8d the deferred optimizer |
| 06 | [Backend: strategies, simulation, metrics, orchestration](06-backend-strategy-engine.md) | S-6.9 manual rules, S-6.10 ML strategy, S-6.11 trade builder, S-6.12 costs, S-6.13 simulator, S-6.14 metrics, S-6.15 benchmark, S-6.16 orchestrator, S-6.17 training data and artifacts, S-6.21 periods, S-6.22 … S-6.23 hyperparameter search, S-6.24 confirmed fit |
| 07 | [Backend: jobs, API, error handling](07-backend-api-and-jobs.md) | S-6.18 job queue, S-6.19 routers, S-6.20 frontend contract, S-8 API contracts, S-9 state machine and sequences, S-10 the full error table |
| 08 | [Frontend](08-frontend.md) | S-12 — screens, catalog-driven controls, the rule-tree editor, states, accessibility |
| 09 | [Security and observability](09-security-and-observability.md) | S-13 (not applicable — no LLM), S-14 trust boundaries and abuse cases, S-15 logging, metrics, tracing and the `make check` guard rails |
| 10 | [Acceptance cases](10-acceptance-cases.md) | S-16 — 84 live cases, each runnable as written, with its requirement, kind, entry point, expectation and level |
| 11 | [Test plan, edge cases, seams, break anchors](11-test-plan.md) | S-17 one block per component, S-18 the edge-case catalog, S-22 testability seams, S-23 the 37 break anchors |
| 12 | [Rollout, risks, open questions, change log](12-rollout-risks-open-questions.md) | S-19 install and rollback, S-20 twelve live risks, S-21 open questions, the change log |
| 13 | [ML4T reuse map](13-ml4t-reuse-map.md) | S-25 — for every ML4T source file: copy, adapt, reference or drop, and the exact permitted change |
| — | [research/ml4t-inventory.md](research/ml4t-inventory.md) | Working notes: the full inventory of the ML4T projects with exact signatures, formulas and the US-market items needing adaptation |

## Reading order

- **To understand what is being built**: 00, then 01.
- **To implement a component**: 00 §S-2 and §S-3, then the component's own section in 04–08, then its block in 11 and its cases in 10. Each component section is written to be implementable from itself alone.
- **To reuse ML4T code**: 13 first, then the component section it maps to.
- **To add anything after Phase 1**: 01, which names the file to write and the line to register.

## Conventions

- Section IDs (`S-n`, `S-n.m`), requirement IDs (`R-n`), assumption IDs (`A-n`), decision IDs (`D-n`), acceptance-case IDs (`AC-<area>-<n>`) and break IDs (`B-n`) are **global across these documents** and are never renumbered or reused. An amendment adds new IDs and marks old ones retired, so references from code, tests and commits stay valid.
- Every section cites the requirements it serves. Every requirement has at least one section and one acceptance case; every `must` requirement has a happy case and a failure case.
- Every file, class, function, table, column, constant and error code named here is the name to use. The spec contains no placeholder names.
- "Not applicable" always comes with a reason. Nothing is silently omitted.

## Status summary

| Item | State |
|---|---|
| Requirements | 21, of which 17 `must`, 3 `should`, 1 `could` |
| Assumptions | 9 live, each stated with the consequence if wrong; A-1 retired at 1.2.0 |
| Components | 25 (S-6.0 … S-6.24), plus S-6.8d recording one deferred component |
| Tables | 11, across 5 migrations |
| Extension points | 17 registries built, across 18 listed extension points (S-24.1 … S-24.17, S-24.19); S-24.9 is declared with no Phase 1 member, and S-24.18 lists what is deliberately fixed |
| Acceptance cases | 84 live, plus 3 retained as retired IDs |
| Break anchors | 37, covering every case kind |
| Blocking open questions | none. Q-1 and Q-2 were closed at 1.2.0 by deferring objective-based optimization of indicator parameters (D-6); they must be answered before S-6.8d is built. Model hyperparameters are not affected: they are searched per family over the validation period (R-20). |
