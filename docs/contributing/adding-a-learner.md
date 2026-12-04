# Adding a learner

A learner is one model family: `linear_regression`, `decision_tree`,
`random_forest`, `q_learning` today. Adding a fifth is a few new files under
`backend/app/domain/learners/` plus two registration lines — no edit to the fit
service, the backtest orchestrator, the ML strategy, the catalog endpoint or the
frontend.

Read first:
- [`CONTRIBUTING.md`](../../CONTRIBUTING.md) — dev setup, the gate, PR expectations.
- The code that defines the contract you are implementing:
  `backend/app/domain/learners/learner.py` (the learner interface) and
  `backend/app/domain/learners/builtin_learners.py` (the four families and what
  each one supplies), `backend/app/domain/learners/learner_definition.py` plus
  `backend/app/domain/learners/learner_registry.py` (the uniform registry rule)
  and `backend/app/repositories/file_system_model_artifact_repository.py` (the
  artifact store).

Sibling guides: [adding an indicator](adding-an-indicator.md),
[adding a platform feature](adding-a-platform-feature.md).

## 1. The `Learner` contract

`backend/app/domain/learners/learner.py` is a `runtime_checkable` `Protocol`
with exactly two methods:

```python
class Learner(Protocol):
    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None: ...
    def query(self, points: numpy.ndarray) -> numpy.ndarray: ...
```

There is no base class to inherit. Your learner is a plain class in its own file
(`backend/app/domain/learners/<family>_learner.py`) that happens to have those
two methods. `data_x` is a 2-D float array of feature columns; `data_y` is a 1-D
float array of labels or rewards; `query` returns one float per input row.

Two conventions the existing families all follow, and you should too:

- **Querying before fitting raises.** Every family raises
  `UntrainedLearnerError` (`backend/app/exceptions/untrained_learner_error.py`)
  from `query`, with `details={"learner": ...}`. There is a parametrised test
  (`test_every_untrained_learner_raises` in
  `backend/tests/unit/test_learners.py`) that expects this.
- **Randomness is injected, never global.** A stochastic family takes
  `random_state: numpy.random.Generator | None` in its constructor and uses it
  for every draw. `backend/app/services/learner_construction.py::construct_learner`
  inspects your constructor signature and passes the seeded generator *only* if
  the parameter is named exactly `random_state`. A deterministic family simply
  omits it. Do not read `numpy.random` module-level functions — a backtest must
  reproduce from its seed.

### Classification vs regression

`backend/app/domain/learners/decision_tree_learner.py` declares
`LearnerTask = Literal["regression", "classification"]`, and the task constants
live in `backend/app/constants/learners.py` as `TASK_REGRESSION` /
`TASK_CLASSIFICATION`. The distinction decides what `query` returns and, through
`LearnerDefinition.label_kind`, how the strategy turns a prediction into a
position:

- `label_kind=LABEL_KIND_CLASS` with a classifier: `query` returns a position
  directly (`-1`, `0`, `1`), which
  `backend/app/domain/strategies/ml_strategy.py::_to_positions` rounds and
  clips.
- A regression family predicts a forward return, which is mapped through stored
  label thresholds instead. Note that this is currently wired by learner key:
  `backend/app/services/trained_strategy_loader.py::_thresholds` returns
  thresholds only when `definition.key == LEARNER_KEY_LINEAR_REGRESSION`. A new
  *regression* family must extend that rule, which makes it a change outside
  `domain/learners/` — flag it in the PR.
- `label_kind=LABEL_KIND_REWARD` (Q-learning) means the label column carries
  rewards rather than classes; the reward column is produced by
  `backend/app/domain/labeling/daily_return_reward_builder.py`.

`requires_discretized_features=True` additionally makes the pipeline fit and
persist a `QuantileDiscretizer` and hand your learner a single integer state
column instead of raw features.

### Ensembles: `BaggingLearner`

`backend/app/domain/learners/bagging_learner.py` is reusable: it takes a
`learner_factory: Callable[[], Learner]` — a zero-argument callable that builds
one fresh bag — and nothing else about the wrapped family. It bootstrap-samples
rows with its injected generator, fits one learner per bag, and aggregates with
one of two modes from `backend/app/constants/learners.py`:

- `AGGREGATION_MAJORITY_VOTE` — per-row modal prediction via
  `backend/app/domain/learners/label_mode.py::compute_label_mode`, which breaks
  a tie by returning `TIE_BREAK_LABEL` (`0`, i.e. cash). Use for classifiers.
- `AGGREGATION_MEAN` — per-row mean across bags. Use for regression.

`backend/app/domain/learners/random_forest_learner.py` is the pattern to copy:
it is a thin facade that constructs a `BaggingLearner` with
`learner_factory=lambda: RandomTreeLearner(leaf_size=..., task=..., random_state=self.random_state)`
and forwards `add_evidence` / `query` / `query_with_confidence` to it. It also
exposes `fitted_bags` / `restore_bags` on the bagging learner so a serializer
can read and reinstate the ensemble without pickling anything.

## 2. Confidence: `query_with_confidence`

A family that can express a per-prediction confidence satisfies the narrower
`ConfidenceLearner` protocol
(`backend/app/domain/learners/confidence_learner.py`):

```python
def query_with_confidence(self, points: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
    """Returns the predictions and a per-prediction confidence in [0, 1]."""
```

`MLStrategy._predict` does `isinstance(self._learner, ConfidenceLearner)`; a
family without the method is simply given `FULL_CONFIDENCE = 1.0` for every bar,
so the confidence filter becomes a no-op for it. Implementing the method is
optional — implementing it badly is not.

### ⚠️ Confidence is NOT a calibrated probability

The number you return is compared **directly**, with no rescaling and no
calibration, against a user-entered threshold. The whole mechanism is three
lines:

- `backend/app/models/api/ml_strategy_config.py` — `minimum_confidence: float`,
  default `MINIMUM_CONFIDENCE_DEFAULT = 0.7`
  (`backend/app/constants/strategies.py`).
- `backend/app/domain/strategies/ml_strategy.py::_apply_filters` —
  `is_confident = float(confidence) >= self._config.minimum_confidence`. A bar
  that is not confident holds the previous position instead of acting.

`BaggingLearner`'s confidence is **bag vote agreement**: the fraction of bags
whose prediction equals the aggregated prediction
(`(bag_predictions == aggregated).mean(axis=BAG_AXIS)`). For a 3-class problem
that quantity is bounded well below 1.0 in practice and biased toward the modal
class — a near-unanimous forest is rare, and a 0.7 default threshold can
therefore silence almost every signal. With `AGGREGATION_MEAN` it is even
stranger: agreement is measured as exact equality against a *mean*, which
continuous bag predictions essentially never hit.

So, when you add a learner that reports confidence:

1. Document in the class docstring **what the number means** (vote agreement?
   predicted-class probability? inverse prediction variance? distance from a
   decision boundary?).
2. Document **the range it actually attains** on a realistic problem, not just
   the `[0, 1]` the protocol promises.
3. If it is not comparable to the existing families' numbers, say so loudly —
   `minimum_confidence` is a single shared knob and a user who tuned `0.7`
   against a forest will carry that value over to your family.

## 3. The serialisation contract

Serialisation is **not optional**. A learner that cannot round-trip cannot be
fitted: `ModelFitService` calls `serializer.to_state(learner)` as part of
building the artifact, and `LearnerSerializerRegistry.get` raises
`LearnerSerializerMissingError` (`ERR_LEARNER_SERIALIZER_MISSING`) for a family
registered without one.

Implement `backend/app/domain/learners/learner_serializer.py::LearnerSerializer`
in `backend/app/domain/learners/serializers/<family>_serializer.py`:

```python
class LearnerSerializer[LearnerT: Learner](ABC):
    @property
    def learner_key(self) -> str: ...
    def to_state(self, learner: LearnerT) -> dict[str, numpy.ndarray]: ...
    def from_state(self, state: Mapping[str, numpy.ndarray],
                   parameters: Mapping[str, object]) -> LearnerT: ...
```

Hard rules, all of them load-bearing:

- **Named arrays only — never a pickle.** The artifact is a compressed `.npz`
  written by `backend/app/repositories/file_system_model_artifact_repository.py`
  and read back with `numpy.load(..., allow_pickle=False)`. Anything that is not
  an array (an `int`, a `str`, a task name) travels as a 0-d array and comes
  back via `.item()`. See `RandomForestSerializer` for the idiom.
- **No ragged arrays.** Bags differ in depth, so `RandomForestSerializer` stores
  each bag under its own positional key (`tree_{index}`) plus a `bags` count,
  rather than stacking into an object array. Do the same for variable-shaped
  state.
- **Read state through a public seam.** `to_state` must not touch privates; the
  learner exposes a `fitted_*` property (raising `UntrainedLearnerError` when
  unfitted) and a `restore_*` method. Add that pair to your learner.
- **`from_state` must rebuild an equivalent learner, not just the arrays.** It
  gets the version's resolved hyperparameters in `parameters` for any
  constructor value the state does not carry; prefer carrying it in the state
  and `del parameters`, as the random-forest serializer does.
- **The artifact is SHA-256 verified on load.** `save` returns an
  `ArtifactLocation(relative_path, sha256)`; `load` re-hashes the bytes and
  raises `ModelArtifactCorruptError` on a mismatch, a missing file, or a path
  that resolves outside the artifact directory. The archive also carries
  `format_version` and refuses anything newer than
  `MAXIMUM_ARTIFACT_FORMAT_VERSION`. Practical consequence: **you cannot change
  an existing serializer's state layout in place** — old rows point at files
  written by the old layout, so a layout change is a format-version change.

`backend/app/services/trained_strategy_loader.py` is the read path:
`serializer.from_state(artifact.learner_state, record.hyperparameters)`. The
feature columns, discretizer edges and label thresholds all come back from the
artifact rather than being recomputed, so a restored model is the one that was
fitted.

## 4. Registration

Two files, two lines, nothing else:

1. `backend/app/domain/learners/builtin_learners.py` — one
   `registry.register(LearnerDefinition(...))` call inside
   `register_builtin_learners`. The definition
   (`backend/app/domain/learners/learner_definition.py`) carries `key`, `label`,
   `factory`, `parameters` (a tuple of `ParameterSpec` — see the
   [indicator guide](adding-an-indicator.md) for how those are written),
   `requires_discretized_features` and `label_kind`.
2. `backend/app/domain/learners/builtin_serializers.py` — one
   `registry.register(YourSerializer())` inside
   `register_builtin_serializers`.

Also add your key and label as `Final` constants in
`backend/app/constants/learners.py` (`LEARNER_KEY_*`, `LEARNER_LABEL_*`) and
append the key to `LEARNER_KEYS`; add it to `SEARCHING_LEARNER_KEYS` only if the
family's own hyperparameter method is a real search.

Both registries are populated from the single composition root
`backend/app/dependencies.py::build_registries`. You do not edit it.

Downstream of registration, with no further change:

- `backend/app/routers/catalog_router.py` serves the family and its parameters
  from `registries.learners.all()`, so the frontend picks it up from the catalog
  (nothing in `frontend/src` hardcodes a learner key).
- `backend/app/services/registry_consistency_checker.py` validates stored
  `trained_models` / `search_runs` learner keys against the registry at startup.

One thing registration *does* require beyond the two lines: a hyperparameter
search method. `HyperparameterSearchRegistry`
(`backend/app/domain/search/hyperparameter_search_registry.py`) is keyed by
`learner_key`, and `registries.searches.get(key)` raises
`UnknownSearchMethodError` for a family with no method. If your family has no
parameters to search, register `NoSearchRequired(learner_key=...)` for it in
`backend/app/domain/search/builtin_searches.py`, as the three searching families
already do for their opt-out. `backend/tests/unit/test_registry_contracts.py`
also asserts that every parameter a search sweeps is declared on the matching
`LearnerDefinition`.

## 5. Worked example: `random_forest`, end to end

| Piece | File |
| --- | --- |
| Key, label, defaults, bounds | `backend/app/constants/learners.py` — `LEARNER_KEY_RANDOM_FOREST`, `LEARNER_LABEL_RANDOM_FOREST`, `DEFAULT_BAGS`, `MINIMUM_BAGS`, `MAXIMUM_BAGS` |
| The learner | `backend/app/domain/learners/random_forest_learner.py` — facade over `BaggingLearner`, `learner_factory=lambda: RandomTreeLearner(...)`, `aggregation=AGGREGATION_MAJORITY_VOTE`; exposes `fitted_trees` / `restore_trees` |
| The bag | `backend/app/domain/learners/random_tree_learner.py` (subclass of `DecisionTreeLearner`, differing only in split choice) |
| Ensemble mechanics | `backend/app/domain/learners/bagging_learner.py` + `label_mode.py` |
| Confidence | `RandomForestLearner.query_with_confidence` → `BaggingLearner.query_with_confidence` → bag vote agreement |
| Serializer | `backend/app/domain/learners/serializers/random_forest_serializer.py` — `bags`, `leaf_size`, `task` as 0-d arrays plus `tree_{index}` per bag |
| Registration (learner) | `builtin_learners.py`, with `parameters=(LEAF_SIZE_PARAMETER, BAGS_PARAMETER)`, `requires_discretized_features=False`, `label_kind=LABEL_KIND_CLASS` |
| Registration (serializer) | `builtin_serializers.py` — `registry.register(RandomForestSerializer())` |
| Search method | `backend/app/domain/search/leaf_size_bag_count_grid_search.py::LeafSizeBagCountGridSearch` (`learner_key` → `random_forest`), registered in `backend/app/domain/search/builtin_searches.py` along with the `NoSearchRequired` alternative via `SEARCHING_LEARNER_KEYS` |
| Construction at fit time | `backend/app/services/learner_construction.py` passes `random_state` because the constructor names it |
| Tests | `backend/tests/unit/test_learners.py::test_random_forest_returns_labels_and_bounded_confidences`, `test_untrained_random_forest_refuses_to_query`; `backend/tests/unit/test_learner_serializers.py` |

To add a sixth family, that table is your checklist.

## 6. Testing a new learner

The general test-coverage rule and the gate live in
[`CONTRIBUTING.md`](../../CONTRIBUTING.md). Learner-specific, a new family needs:

1. **Fit and query**, in `backend/tests/unit/test_learners.py`. Mirror the
   existing cases: a fitted learner's predictions are in the expected label set,
   accuracy on a synthetic separable dataset clears a floor, and an unfitted
   learner raises `UntrainedLearnerError`. Add your family to the parametrised
   `test_every_untrained_learner_raises` and to the registry case that asserts
   the registry serves every family and rejects an unknown key.
2. **Confidence bounds**, if you implement `query_with_confidence`: assert the
   returned array stays within `[0, 1]`, and assert the *realistic* range you
   documented in §2.
3. **A serialise-and-restore round trip**, in
   `backend/tests/unit/test_learner_serializers.py`. The existing file's rule is
   the right one and is stronger than comparing state dicts: fit, `to_state`,
   `from_state`, then require the restored learner's `query` output to be
   **identical** to the original's.
4. If the family changes the artifact's shape, extend
   `backend/tests/integration/test_model_artifact_repository.py` (real `.npz`
   round trip, digest verification) rather than asserting on the archive in a
   unit test.

Registry wiring is covered for you once you register: the contract tests in
`backend/tests/unit/test_registry_contracts.py` and
`backend/tests/integration/test_registry_consistency.py` fail if your definition
or serializer is missing a field, has a duplicate or empty key, or exposes a
malformed `ParameterSpec`.

Commands (from the repo root):

```bash
make test        # cd backend && uv run pytest -q
make check-api   # the backend gate: ruff format --check, ruff check, mypy app,
                 # lint-imports, alembic check, pytest tests/unit tests/integration tests/api
make check       # check-api + check-web
```

Or a single file directly: `cd backend && uv run pytest tests/unit/test_learners.py -q`.

`make check-api` must pass before you open the PR. `lint-imports` enforces the
layering contracts in `backend/pyproject.toml`, so a learner that reaches into
`app.services` or `app.repositories` fails the gate.
