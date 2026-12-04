# Adding an indicator

This guide covers the indicator path only. For dev setup, the `make check` gate, the
test-coverage rule and PR expectations, see the root
[`CONTRIBUTING.md`](../../CONTRIBUTING.md). For learners see
[`adding-a-learner.md`](./adding-a-learner.md); for anything that touches layering, constants,
exceptions, Alembic or the frontend see
[`adding-a-platform-feature.md`](./adding-a-platform-feature.md).

## Does "just implement the interface" hold?

Mostly, and the exceptions are worth knowing before you start.

It holds for a close-only indicator: one pure function, one `IndicatorDefinition` added to
`register_builtin_indicators`, one unit test. No migration, no API change, no frontend change,
no DB seeding by hand — the stored configuration row is created lazily on the first read of the
registry.

It does not hold in three places:

1. **There is no class or `Protocol` to implement.** Indicators are stateless, so the abstraction
   is a *dataclass entry wrapping a callable*, not a subclass. Nothing type-checks your function's
   signature against its declared parameters; `IndicatorDefinition.function` is typed
   `Callable[..., pd.Series]`. A parameter name in a `ParameterSpec` that your function does not
   accept fails at call time with a `TypeError`, not at registration. Keep the two in lockstep by
   hand.
2. **Anything that needs more than the close series is not wired.** `IndicatorDefinition` has an
   `input_columns` field defaulting to `("close",)`, but
   `backend/app/services/indicator_service.py::IndicatorService._compute` currently rejects any
   definition whose `input_columns` differ from `("close",)`:

   ```
   IndicatorComputationError(details={..., "reason": "multi_column_indicators_are_not_wired"})
   ```

   So OBV, VWAP or anything using volume, high or low is a platform change (widening the
   repository read from `get_close_series` to a bar frame), not an indicator addition. That is a
   feature, not an indicator — see the platform-feature guide.
3. **Causality is on you.** Nothing in the test suite or the service checks that your indicator
   does not peek at the future. See [Testing](#testing) below.

## Where the code lives

All under `backend/app/domain/indicators/`:

| File | What it holds |
|---|---|
| `indicator_functions.py` | The pure functions. `pd.Series` in, `pd.Series` on the same index out. |
| `indicator_definition.py` | `IndicatorDefinition` — the catalog entry, and `warmup_bars()`. |
| `parameter_spec.py` | `ParameterSpec`, the kind and warmup constants, and value validation. |
| `indicator_registry.py` | `IndicatorRegistry` (`register` / `get` / `all`) and the module-level `INDICATOR_REGISTRY`. |
| `builtin_indicators.py` | `register_builtin_indicators(registry)` — **the single registration point.** |

Supporting pieces you will read but not edit: `backend/app/constants/indicators.py` (every key,
default and bound), `backend/app/services/indicator_service.py` (warmup and frame construction),
`backend/app/services/indicator_registry_service.py` (stored configurations),
`backend/app/models/orm/indicator_config.py` (the `indicator_configs` table).

## `ParameterSpec`

One configurable argument of your function. Fields: `name`, `label`, `kind`, `default`,
`description`, `minimum`, `maximum`, `allowed_values`, `warmup_contribution`.

`kind` is one of the constants `KIND_INT`, `KIND_FLOAT`, `KIND_ENUM`. `ParameterSpec.validate_value`
enforces it: an int kind rejects a non-integral value, bounds are checked against `minimum` /
`maximum`, and an enum kind requires membership of `allowed_values`. A violation raises
`InvalidParameterValueError` carrying the parameter name, the offending value and the single bound
it broke. You never call this yourself — `app/services/parameter_resolver.py::ParameterResolver`
does, wired for indicators in `app/dependencies.py` as
`ParameterResolver(lambda key: registries.indicators.get(key).parameters)`. The resolver always
returns one entry per declared parameter, filling defaults for anything the caller omitted, so a
stored strategy version is complete and immune to a later change of default.

`builtin_indicators.py` has two private helpers, `_window_spec` and `_span_spec`, so the common
shapes are declared once. Use them when your parameter is a plain rolling window or an EWM span.

## Warmup: the one thing that is not optional

`IndicatorService` loads extra history before the evaluation window so that the first requested bar
already has a fully-formed value. It computes how much *without knowing what any indicator does* —
entirely from `warmup_contribution`.

The chain, concretely:

1. `ParameterSpec.warmup_contribution` is `WARMUP_WINDOW`, `WARMUP_SPAN` or `WARMUP_NONE`
   (the default).
2. `IndicatorDefinition.warmup_bars(resolved)` sums over the parameters: a `WARMUP_WINDOW`
   parameter contributes its own resolved value; a `WARMUP_SPAN` parameter contributes
   `SPAN_WARMUP_MULTIPLIER` (currently `2`, in `app/constants/indicators.py`) times its value,
   because an exponential average needs several spans before its level stops depending on where it
   started; `WARMUP_NONE` contributes nothing. Non-numeric (enum) values are skipped.
3. `IndicatorService.warmup_bars(specs)` takes the **maximum** over the requested indicators,
   multiplies by `settings.warmup_safety_multiplier` (default `1.5`, `ge=1.0`, in
   `app/config/settings.py`), rounds up, and floors the result at `MINIMUM_WARMUP_BARS` (30).
   With no indicators at all it returns that floor.
4. `IndicatorService.warmup_start` converts that bar count into a date by shifting back over the
   stored **trading** calendar (`TradingCalendarService.shift_trading_days`), not calendar days. If
   the calendar does not reach back far enough it raises `InsufficientWarmupError`.
5. `build_indicator_frame` loads the close series from `warmup_start` to `end_date`, computes every
   column, slices back to `[start_date, end_date]`, and then calls `_reject_nulls`: **any NaN
   inside the evaluation slice is an error**, raised as `IndicatorComputationError` with the per-column
   null counts.

That last step is why a wrong `warmup_contribution` is not a cosmetic mistake. Declare `WARMUP_NONE`
on a parameter that really does lengthen the lookback and your indicator will either fail loudly on
the null check or — worse — silently shorten nobody's training set only because the safety
multiplier happened to cover you. Rule of thumb: declare the contribution if increasing the
parameter makes the first valid output arrive later.

A parameter can legitimately declare `WARMUP_NONE` even though your function uses it: MACD's
`fast_span` does, because `slow_span` and `signal_span` already dominate the lookback and the sum
over all three would over-reach. Bollinger's `num_std` and volatility's `trading_days_per_year`
declare it because they scale a value rather than extend a lookback.

## Registering it

One call site: `register_builtin_indicators(registry)` in
`backend/app/domain/indicators/builtin_indicators.py`. It is invoked from
`backend/app/dependencies.py::build_registries`, which populates every registry in one place at
startup, for both the API process and the worker.

Add your key to `backend/app/constants/indicators.py` as an `INDICATOR_KEY_*` constant — never a
string literal at the registration site — along with any default and bound your specs need. Keys
are stored in a `String(64)` column (`PLUGIN_KEY_LENGTH` in
`backend/app/models/orm/indicator_config.py`), so keep them short and `snake_case`.

Registering is the only step needed to make it visible:

- `GET /api/catalog/indicators` (`catalog_router.py`, route table entry
  `CATALOG_INDICATORS`) serialises `registries.indicators.all()` straight out of the registry,
  adding `output_name`.
- `GET /api/indicators`, `GET /api/indicators/{indicator_key}` and the version/usage endpoints
  (`indicators_router.py` over `IndicatorRegistryService`) join the registry with the stored
  configurations.
- `POST /api/catalog/indicators/preview` computes a frame for plotting.

There is no `CHECK` constraint on `indicator_key` anywhere, deliberately: adding an
implementation must not require a migration. Note that the `RegistryConsistencyChecker`
(`app/services/registry_consistency_checker.py`), which catches stored plugin keys no registry can
resolve, does **not** currently cover `indicator_configs.indicator_key` — so a *removed* indicator
leaves orphan configuration rows that no check reports. Adding one is unaffected.

## How `indicator_configs` rows relate to your implementation

`indicator_configs` is one stored configuration of one registered indicator: `indicator_key`,
`version_number`, `parameters` (JSONB), `plot_axis`, `warmup_bars`, `reading_note`, `caveat_note`,
`is_active`. Rows are never updated — changing a parameter inserts the next version and makes it
active, so a strategy version pinned to an older configuration keeps exactly the parameters it was
built with. A partial unique index on `(indicator_key) WHERE is_active` makes "one active
configuration per indicator" a database invariant.

You do not insert a row. `IndicatorRegistryService._seed` does it lazily and idempotently: the
first read of the registry materialises a version-1 active row for every registered indicator that
has none, built from your definition — each `ParameterSpec.default` into `parameters`,
`default_plot_axis` into `plot_axis`, `definition.warmup_bars(defaults)` into `warmup_bars`, and
`default_reading_note` / `default_caveat_note` into the note columns. Seeding happens on write-ish
paths only; `stored_active_configuration_ids()` exists precisely so a plain `GET` does not write.

So the prose and axis on your `IndicatorDefinition` are **seeds, not the truth**. Once a row exists,
the stored configuration owns the axis and the notes, and editing them in the UI does not touch
your file. Correspondingly, editing your file later does not retro-change a seeded row.

A strategy version references a configuration id plus a `column_name` (the frame column the
indicator's output lands in, which defaults to the indicator key). `ResolvedIndicatorSpec`
(`indicator_key`, `column_name`, `resolved`) is what `IndicatorService` consumes.

## What the UI needs

Nothing. The indicator screens are entirely registry-driven: no indicator key appears anywhere in
`frontend/src`. The catalog and `/api/indicators` responses carry the label, description, parameter
specs with bounds and defaults, the notes and the `plot_axis`, and
`frontend/src/components/indicator-*.tsx` render whatever arrives. `frontend/src/constants/plot.ts`
reads the indicator's own `plot_axis` rather than guessing.

Two consequences worth acting on:

- `default_plot_axis` is your only layout decision. It defaults to `PLOT_AXIS_OSCILLATOR`; set
  `PLOT_AXIS_PRICE` only if your output is in the price's own units. All seven current indicators
  are ratios, percentages or bounded scores, so none overrides it.
- `description`, `default_reading_note` and `default_caveat_note` are user-facing copy on the
  indicator screens. Write them. An indicator with empty notes renders as a blank pane. Make sure
  the prose actually matches the arithmetic — some existing notes describe momentum and the moving
  average ratio as "above 1.0" while the functions subtract 1 and are centred on 0, which is
  exactly the kind of drift to avoid in a new entry.

You do not need `make api-types`: adding an indicator changes no response shape, only the data.

## Worked example: `bollinger_percent_b`

End to end, the four places it exists.

**1. Constants** — `backend/app/constants/indicators.py`:
`INDICATOR_KEY_BOLLINGER_PERCENT_B = "bollinger_percent_b"`, plus `BOLLINGER_WINDOW_DEFAULT`,
`BOLLINGER_NUM_STD_DEFAULT`, `BOLLINGER_NUM_STD_MINIMUM`, `BOLLINGER_NUM_STD_MAXIMUM`.

**2. The function** — `backend/app/domain/indicators/indicator_functions.py`:

```python
def bollinger_percent_b(
    prices: pd.Series,
    window: int = BOLLINGER_WINDOW_DEFAULT,
    num_std: float = BOLLINGER_NUM_STD_DEFAULT,
) -> pd.Series:
    """(price - SMA(window)) / (num_std * rolling_std(window)), ddof = 1."""
    rolling_mean = prices.rolling(window).mean()
    rolling_std = prices.rolling(window).std(ddof=STANDARD_DEVIATION_DEGREES_OF_FREEDOM)
    return (prices - rolling_mean) / (num_std * rolling_std)
```

Note the shape every indicator follows: first positional argument is the close series; every other
argument is keyword-with-default, named exactly as its `ParameterSpec.name`, because
`IndicatorService._compute` calls `definition.function(prices, **spec.resolved)`. `rolling` leaves
leading NaNs, which is correct — the warmup is what keeps them out of the evaluation slice. No
`.shift(-1)`, no `.bfill()`, nothing that reads an index position greater than the current one.

**3. The definition** — in `register_builtin_indicators`:

```python
registry.register(
    IndicatorDefinition(
        key=INDICATOR_KEY_BOLLINGER_PERCENT_B,
        label="Bollinger %B",
        function=indicator_functions.bollinger_percent_b,
        output_name=INDICATOR_KEY_BOLLINGER_PERCENT_B,
        description="Where the close sits inside its Bollinger band, as a fraction: ...",
        default_reading_note="Below 0.0 the close is under the lower band, ...",
        default_caveat_note="Unbounded, not 0 to 1. A tree learner handles that; ...",
        parameters=(
            _window_spec(BOLLINGER_WINDOW_DEFAULT, "Sessions in the moving average and the standard deviation."),
            ParameterSpec(
                name="num_std",
                label="Standard deviations",
                kind=KIND_FLOAT,
                default=BOLLINGER_NUM_STD_DEFAULT,
                description="How far the bands sit from the average.",
                minimum=BOLLINGER_NUM_STD_MINIMUM,
                maximum=BOLLINGER_NUM_STD_MAXIMUM,
                warmup_contribution=WARMUP_NONE,
            ),
        ),
    )
)
```

`_window_spec` supplies `kind=KIND_INT`, bounds `MINIMUM_INDICATOR_WINDOW`..`MAX_INDICATOR_WINDOW`
(2..250) and `warmup_contribution=WARMUP_WINDOW`. `num_std` scales the bands rather than extending
the lookback, hence `WARMUP_NONE`. With the default window of 20, `warmup_bars({...})` returns 20;
`IndicatorService` pads it to 30 (`ceil(1.5 * 20)`), which also happens to equal the floor.

**4. The test** — `backend/tests/unit/test_indicator_functions.py::test_bollinger_percent_b_matches_the_hand_computed_value`.

Nothing else. No migration, no router change, no frontend change.

## Testing

The general test rules are in [`CONTRIBUTING.md`](../../CONTRIBUTING.md); this is what is specific
to an indicator.

### Hand-computed expectations

`backend/tests/unit/test_indicator_functions.py` is the pattern. A module-level `prices` fixture
builds a deterministic 300-bar business-day series — a linear trend plus a sine, so a rolling window
and an exponential window cannot coincide by accident — and each test recomputes the expected value
*from the series by hand*, not by calling the function again. The Bollinger test, for example, slices
the last `window` bars, takes `mean()` and `std(ddof=1)` directly, and asserts:

- the result index equals the input index,
- the last value matches to `TOLERANCE` (`1e-9`) via `pytest.approx`,
- the leading `window - 1` values are NaN.

Mirror all three for your indicator: value, index preservation, and where the NaNs stop. Bounded
indicators also get a range assertion (the RSI test asserts `0.0 <= value <= 100.0`). Put constants
at module level; no magic numbers inline.

Run it with:

```
cd backend && uv run pytest tests/unit/test_indicator_functions.py -q
```

### Known gap: no shift-invariance test

There is currently **no test anywhere in `backend/tests/` that shifts an input series and asserts
the output shifts with it.** Verified: no occurrence of `shift` in any indicator test. The existing
tests check one hand-computed value, index preservation and NaN placement — none of which a
future-peeking indicator would fail. An indicator that read tomorrow's close would pass the suite
and then quietly inflate every backtest built on it, and `IndicatorService` would not catch it
either: its only guard is the null check, which an indicator that peeks forward passes trivially.

So, as the author of a new indicator:

- **Reason about causality explicitly** and say so in your PR. Every operation must read index
  position `i` or earlier: `rolling`, `ewm(adjust=False)`, `diff`, `shift(+n)` and `pct_change`
  are safe; a negative `shift`, `rolling(center=True)`, `bfill`, `interpolate` in either direction,
  or any whole-series statistic (`prices.mean()`, `prices.max()`) used as a level are not.
- **Ideally add the missing test.** The shape: take the fixture series, compute the indicator,
  prepend or append bars, recompute, and assert the overlapping region is unchanged (a causal
  indicator's value at bar `i` cannot depend on bars after `i`). Adding it for your indicator —
  better, parametrised over the whole registry — closes the gap for everyone.
