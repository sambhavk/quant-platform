# 08 — Frontend

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-12 UI

Serves: R-1, R-4, R-5, R-6, R-7, R-8, R-12, R-14, R-17.

React 19 + TypeScript strict + Vite, served on `:5173`. One shell with a left navigation of five destinations: Data, Strategies, Runs, Compare, Jobs. Every data-driven component renders four explicit states — loading (skeleton), empty (a sentence plus the action that fills it), error (`error_code`, `message`, a retry button), success. All copy from `constants/copy.ts`. Accessibility: every control has a `<label>` associated by `htmlFor`; charts carry `role="img"` with an `aria-label` summarizing the series and the metric values, and each chart is accompanied by a visually-hidden data table so the content is not chart-only; the focus order follows the visual order; error states use `role="alert"`; colour is never the only signal — gain and loss also carry a `+` or `−` prefix.

### S-12.0 Catalog-driven controls (`components/catalog-select.tsx`)
One generic select bound to a `GET /api/catalog/*` response: props are `catalog` (the registry path), `value`, `onChange`, `label` and an optional `filter`. Every entity dropdown in the UI — exchange, timeframe, vendor, indicator, learner, label builder, rule operator, cost model, impact model, position sizer, benchmark policy, metric, strategy kind — is an instance of it, paired with `parameter-control.tsx` for that entry's `parameters`. Consequence, and the UI half of R-18: registering a new implementation on the backend makes it selectable with no frontend change (AC-ext-5). An exchange select is rendered only when more than one exchange is enabled, so the Phase 1 single-venue UI shows no redundant control while the code path is already general.

### S-12.1 Data page (`pages/data-page.tsx`)
Symbol universe table (symbol, name, first bar, last bar, bar count, missing trading days) with Add symbol and Delete. A Calendar card showing the stored calendar's first and last date and a Sync calendar control. A Sync bars panel: multi-select symbols, date range, Start sync → enqueues and shows the job's progress bar inline. Empty state: "No symbols yet. Add an NSE symbol to begin." Error state for `ERR_CALENDAR_NOT_COVERED` surfaces a Sync calendar shortcut.

### S-12.2 Strategies page (`pages/strategies-page.tsx`)
Table of strategies (name, kind, symbol, current version, trained?, last run Sharpe) with New strategy, Archive, and a row action to open the builder at a new version.

### S-12.3 Strategy builder shell (`pages/strategy-builder-page.tsx`)
A four-step wizard driven by `use-strategy-draft`, which keeps the draft in component state and persists only on the final submit: (1) Basics — name, kind, symbol, seed, `allow_short`; (2) Indicators; (3) Logic (manual rules or ML configuration, by kind); (4) Review — the resolved parameter table with a provenance badge per row (`manual` or `default`), then Save version. Navigating back never loses entered values.

### S-12.4 Indicator and parameter controls (`components/indicator-picker.tsx`, `components/parameter-control.tsx`)
`parameter-control.tsx` renders from a `ParameterSpec`: a number input for `int`/`float` bounded by `minimum`/`maximum`, a select for `enum`. Each control starts at `spec.default` and shows a Reset to default action; leaving a control untouched sends no entry for that parameter, which is what produces provenance `default` rather than `manual` (R-6). An out-of-bounds entry is blocked client-side with the bound in the message and is additionally rejected server-side as `ERR_PARAMETER_OUT_OF_RANGE`, so the two checks agree without the frontend owning the bound. The control is generated from the catalog response; no parameter name, default or bound is written in the frontend.

Rule builder (`components/rule-tree-editor.tsx`): a nested editor over `RuleNode`. Each leaf is `[column ▾] [operator ▾] [threshold]`, each branch an AND/OR/NOT group with Add condition and Add group. The column dropdown lists exactly the indicator columns chosen in step 2, so `ERR_UNKNOWN_RULE_COLUMN` is unreachable from the UI. Three rule slots: Long entry (required), Short entry (shown only when `allow_short` is on), Exit (optional). Depth beyond `MAX_RULE_DEPTH` disables Add group with a tooltip.

### S-12.5 ML configuration (`components/ml-strategy-form.tsx`)
Learner select from `GET /api/catalog/learners`, hyperparameter controls from the same `parameter-control.tsx` (used for a manual override, since the search otherwise supplies these values), a label block (forward days, buy quantile, sell quantile), a discretization block shown only when `requires_discretized_features` is true, **training and validation window pickers side by side with the purge gap between them shown as a read-only span in trading days**, `minimum_confidence` and `minimum_holding_days`. The form refuses to submit when the two windows are inverted, overlap or sit closer than `PURGE_TRADING_DAYS` apart, with the server's `ERR_PERIOD_*` codes as the backstop. A Train button on the saved version starts the search job, shows its per-candidate progress, and on success routes to the search review screen of S-12.6.

### S-12.6 Runs and job feedback (`pages/runs-page.tsx`, `pages/run-detail-page.tsx`, `components/job-progress.tsx`)
Runs list: strategy, version, period, window, cumulative return, Sharpe, max drawdown, trade count, created at; sortable by Sharpe and cumulative return; a New run dialog taking the version, both windows, capital, cost model and seed. `job-progress.tsx` polls `use-job-status` every `JOB_POLL_INTERVAL_MS` while non-terminal, shows a determinate bar, a Cancel button while `queued` or `running`, and on failure the `error_code` with its message. Run detail: a metric grid (strategy beside benchmark, in-sample beside out-of-sample), an equity-curve chart with the benchmark overlaid, a drawdown area chart, and a paginated trade table with the cost breakdown expandable per row.

### S-12.7 Export (`components/export-menu.tsx`)
On run detail, a menu with Equity curve CSV, Trades CSV, Metrics CSV, each a direct link to `GET /api/runs/{id}/export?dataset=…` (R-17).

### S-12.8 Compare page (`pages/comparison-page.tsx`)
Select 2 to `MAX_COMPARISON_RUNS` runs; a metric table one column per run with the best value per row emphasized, and one chart of all equity curves normalized to 100 at each run's first common date. Selecting more than the maximum disables the Compare button with a tooltip rather than letting the request fail.

---

## S-13 LLM behavior

Not applicable. The platform contains no LLM component: the four model families are classical supervised and reinforcement learners implemented in numpy (S-6.6), and no prompt, model provider or eval harness exists in Phase 1. The dataset record schema required for LLM components is therefore replaced by the training dataset schema in S-6.7 and the acceptance-case fixture schema in S-17.

---

### S-12.9 Hyperparameter search review (`pages/search-review-page.tsx`, `components/trial-table.tsx`)

Serves R-20, R-21. Reached from the version page's Train action, which starts the search job, and from `GET /api/searches/{id}` once it succeeds.

`trial-table.tsx` renders one row per trial: the hyperparameter combination as a column per searched name, the mean objective, the standard error as `± value`, a Within band marker, the rank, and the fit seconds. Rows are ordered by rank with failed trials last, shown greyed with the copy from `constants/copy.ts` rather than omitted — a combination that could not be fitted is a result the user should see. The recommended row is marked and preselected, and the table states in one line which method produced it and what the objective was, so the recommendation never appears as an unexplained verdict.

Selecting any row and pressing Confirm and fit posts `POST /api/strategies/{id}/versions/{vid}/fit` with that `search_run_id` and `trial_id`. Confirming a row that is not the recommendation requires no extra step and no warning: an override is a first-class choice (R-21), and the difference survives only as `selection_mode` on the model row. An Enter hyperparameters manually control posts the same endpoint with an explicit mapping instead, validated against the same bounds as any other parameter control.

For `linear_regression` the table holds a single row and Confirm and fit is the only action, so the screen behaves identically for every family (S-6.23.4).

Two pieces of copy are mandatory rather than cosmetic, because they are the honest reading of D-16: the Confirm button's helper text states that the model will be refitted on training and validation combined, and once a model exists, the run detail screen labels its `training` and `validation` rows in-sample using the model's `fitted_on`, so the validation metrics are never read as out-of-sample. The only out-of-sample row for such a model is `test`.

A grid with more than `TRIAL_TABLE_HEATMAP_THRESHOLD` rows and exactly two searched hyperparameters additionally renders a heatmap of the mean objective over the two axes, which is the view the user's own `grid_search_leaf_size_and_bags.py` produced; it is a second presentation of the same rows, not a second data source.
