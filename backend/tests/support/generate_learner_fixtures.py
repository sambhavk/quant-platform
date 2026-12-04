"""Regenerates the learner fixture datasets.

Two datasets with deliberately different shapes. The linear one is an exactly
linear cost model: the target is a fixed weighted sum of the features, so a
linear regressor can fit it without error. The step one is bracketed charges
built with `numpy.digitize`: each feature falls into one of three price
brackets and the target is the sum of the bracket prices, so only a model that
can split on thresholds fits it. The seed is fixed and the generated .npz
files are committed, so a test never depends on this script running.

Run from `backend/`: `uv run python -m tests.support.generate_learner_fixtures`
"""

from __future__ import annotations

from pathlib import Path

import numpy

FIXTURE_DIRECTORY = Path(__file__).resolve().parent.parent / "fixtures"
LINEAR_DATASET_FILENAME = "linear_dataset.npz"
STEP_FUNCTION_DATASET_FILENAME = "step_function_dataset.npz"
FIXTURE_SEED = 1489683273
ROW_COUNT = 1000

LINEAR_FEATURE_LOWER_BOUNDS = numpy.array([100.0, 0.0, 1.0, 5.0])
LINEAR_FEATURE_UPPER_BOUNDS = numpy.array([1500.0, 31.0, 6.0, 40.0])
LINEAR_FEATURE_COST_WEIGHTS = numpy.array([0.15, 4.0, 12.0, 1.5])

STEP_FEATURE_LOWER_BOUNDS = numpy.array([100.0, 10.0, 5.0])
STEP_FEATURE_UPPER_BOUNDS = numpy.array([10000.0, 1000.0, 50.0])
STEP_BRACKET_UPPER_LIMITS = (
    numpy.array([3000.0, 7000.0]),
    numpy.array([300.0, 700.0]),
    numpy.array([15.0, 35.0]),
)
STEP_BRACKET_PRICES = numpy.array([0.0, 10.0, 100.0])


def build_linear_dataset(
    random_state: numpy.random.Generator,
) -> tuple[numpy.ndarray, numpy.ndarray]:
    data_x = random_state.uniform(
        LINEAR_FEATURE_LOWER_BOUNDS,
        LINEAR_FEATURE_UPPER_BOUNDS,
        size=(ROW_COUNT, LINEAR_FEATURE_COST_WEIGHTS.shape[0]),
    )
    return data_x, data_x @ LINEAR_FEATURE_COST_WEIGHTS


def build_step_function_dataset(
    random_state: numpy.random.Generator,
) -> tuple[numpy.ndarray, numpy.ndarray]:
    data_x = random_state.uniform(
        STEP_FEATURE_LOWER_BOUNDS,
        STEP_FEATURE_UPPER_BOUNDS,
        size=(ROW_COUNT, STEP_FEATURE_LOWER_BOUNDS.shape[0]),
    )
    data_y = numpy.zeros(ROW_COUNT)
    for feature_index, upper_limits in enumerate(STEP_BRACKET_UPPER_LIMITS):
        bracket_indices = numpy.digitize(data_x[:, feature_index], upper_limits, right=True)
        data_y += STEP_BRACKET_PRICES[bracket_indices]
    return data_x, data_y


def write_fixtures() -> None:
    FIXTURE_DIRECTORY.mkdir(parents=True, exist_ok=True)
    random_state = numpy.random.default_rng(FIXTURE_SEED)
    linear_x, linear_y = build_linear_dataset(random_state)
    numpy.savez(FIXTURE_DIRECTORY / LINEAR_DATASET_FILENAME, data_x=linear_x, data_y=linear_y)
    step_x, step_y = build_step_function_dataset(random_state)
    numpy.savez(FIXTURE_DIRECTORY / STEP_FUNCTION_DATASET_FILENAME, data_x=step_x, data_y=step_y)


if __name__ == "__main__":
    write_fixtures()
