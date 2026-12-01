"""S-6.17's build against a real database and a seeded symbol: AC-ml-1's data
half, the trailing rows the forward label cannot reach, and the shared-edges
path that keeps every trial of one search on one set of bin boundaries.

Only a real calendar and real bars can prove the last two: the dropped count is
a property of the span's last sessions, and the edges are quantiles of the
span's own feature values.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from app.constants.indicators import (
    BOLLINGER_NUM_STD_DEFAULT,
    BOLLINGER_WINDOW_DEFAULT,
    INDICATOR_KEY_BOLLINGER_PERCENT_B,
    INDICATOR_KEY_MOMENTUM,
    INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
)
from app.constants.labeling import (
    LABEL_BUILDER_KEY_DAILY_RETURN_REWARD,
    LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE,
)
from app.constants.learners import (
    LEARNER_KEY_Q_LEARNING,
    LEARNER_KEY_RANDOM_FOREST,
)
from app.constants.simulation import EXECUTION_DELAY_DAYS
from app.constants.strategies import STRATEGY_KIND_ML
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.indicators.builtin_indicators import register_builtin_indicators
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.domain.labeling.daily_return_reward_builder import DailyReturnRewardBuilder
from app.domain.labeling.forward_return_label_builder import ForwardReturnLabelBuilder
from app.domain.labeling.label_builder import LabelBuilder
from app.domain.labeling.quantile_discretizer import QuantileDiscretizer
from app.domain.learners.builtin_learners import register_builtin_learners
from app.domain.learners.learner_registry import LearnerRegistry
from app.models.api.strategy_version_view import StrategyVersionView
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from app.services.indicator_service import IndicatorService
from app.services.null_bar_coverage import NullBarCoverage
from app.services.trading_calendar_service import TradingCalendarService
from app.services.training_data_builder import TrainingDataBuilder
from tests.support.fake_price_source import FakePriceSourceRepository
from tests.support.session_seeding import seed_sessions

pytestmark = pytest.mark.integration

SYMBOL = "RELIANCE"
EXCHANGE_KEY = "NSE"
BAR_COUNT = 400
SPAN_START_INDEX = 120
SPAN_END_INDEX = -5
WARMUP_SAFETY_MULTIPLIER = 1.5
SEED = 7
FORWARD_DAYS = 10
BIN_COUNT = 4
REWARD_HORIZON_BARS = 2
FEATURE_COLUMNS = ("bollinger", "momentum", "ppo")
PROVENANCE_DEFAULT = "default"

LABEL_BUILDER_CLASSES: dict[str, type[LabelBuilder]] = {
    LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE: ForwardReturnLabelBuilder,
    LABEL_BUILDER_KEY_DAILY_RETURN_REWARD: DailyReturnRewardBuilder,
}


def label_builder_factory(key: str, parameters: Any) -> LabelBuilder:
    return LABEL_BUILDER_CLASSES[key](**parameters)


# The view below is built in memory and never inserted, so no pin row is
# written and the id is only there to satisfy the document's shape.
UNPERSISTED_CONFIG_ID = 1


def indicator_config() -> list[dict[str, Any]]:
    return [
        {
            "indicator_key": INDICATOR_KEY_BOLLINGER_PERCENT_B,
            "column_name": FEATURE_COLUMNS[0],
            "indicator_config_id": UNPERSISTED_CONFIG_ID,
        },
        {
            "indicator_key": INDICATOR_KEY_MOMENTUM,
            "column_name": FEATURE_COLUMNS[1],
            "indicator_config_id": UNPERSISTED_CONFIG_ID,
        },
        {
            "indicator_key": INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
            "column_name": FEATURE_COLUMNS[2],
            "indicator_config_id": UNPERSISTED_CONFIG_ID,
        },
    ]


def resolved_parameters() -> dict[str, Any]:
    """The version's own provenance record, which is where every value the
    builder uses comes from (R-9)."""
    return {
        INDICATOR_KEY_BOLLINGER_PERCENT_B: {
            "window": {
                "name": "window",
                "value": BOLLINGER_WINDOW_DEFAULT,
                "provenance": PROVENANCE_DEFAULT,
            },
            "num_std": {
                "name": "num_std",
                "value": BOLLINGER_NUM_STD_DEFAULT,
                "provenance": PROVENANCE_DEFAULT,
            },
        },
        LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE: {
            "forward_days": {
                "name": "forward_days",
                "value": FORWARD_DAYS,
                "provenance": PROVENANCE_DEFAULT,
            }
        },
    }


def version_for(
    learner_key: str, label_builder_key: str, bin_count: int | None
) -> StrategyVersionView:
    config: dict[str, Any] = {
        "indicators": indicator_config(),
        "learner_key": learner_key,
        "label": {"label_builder_key": label_builder_key, "parameter_choices": {}},
    }
    if bin_count is not None:
        config["discretization"] = {"bin_count": bin_count}
    return StrategyVersionView(
        strategy_version_id=1,
        strategy_id=1,
        version_number=1,
        kind=STRATEGY_KIND_ML,
        config=config,
        resolved_parameters=resolved_parameters(),
        allow_short=False,
        seed=SEED,
        symbol_id=1,
        symbol=SYMBOL,
        exchange_key=EXCHANGE_KEY,
        exchange_id=1,
    )


@pytest.fixture
def builder(
    bar_repository: PostgresDailyBarRepository, exchange_adapter: NseExchangeAdapter
) -> TrainingDataBuilder:
    indicator_registry = IndicatorRegistry()
    register_builtin_indicators(indicator_registry)
    learner_registry = LearnerRegistry()
    register_builtin_learners(learner_registry)
    calendar_service = TradingCalendarService(
        bar_repository, FakePriceSourceRepository({}), exchange_adapter
    )
    indicator_service = IndicatorService(
        bar_repository,
        indicator_registry,
        calendar_service,
        WARMUP_SAFETY_MULTIPLIER,
        NullBarCoverage(),
    )
    return TrainingDataBuilder(
        indicator_service=indicator_service,
        label_builder_factory=label_builder_factory,
        discretizer_factory=QuantileDiscretizer,
        calendar_service=calendar_service,
        bar_repository=bar_repository,
        learner_registry=learner_registry,
    )


def test_a_classification_span_yields_aligned_features_and_labels(
    builder: TrainingDataBuilder,
    bar_repository: PostgresDailyBarRepository,
    seeded_symbol: int,
) -> None:
    """AC-ml-1's data half: three indicators, 400 seeded bars, and the feature
    columns in the order the config names them."""
    _, sessions = seed_sessions(bar_repository, seeded_symbol, BAR_COUNT)
    version = version_for(
        LEARNER_KEY_RANDOM_FOREST, LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE, None
    )

    frames = builder.build(
        version,
        sessions[SPAN_START_INDEX],
        sessions[SPAN_END_INDEX],
        fit_discretizer=True,
    )

    assert frames.feature_columns == FEATURE_COLUMNS
    assert frames.row_count > 0
    assert frames.features.shape == (frames.row_count, len(FEATURE_COLUMNS))
    assert frames.labels.shape == (frames.row_count,)
    assert np.isfinite(frames.features).all()
    assert set(np.unique(frames.labels)) == {-1.0, 0.0, 1.0}
    assert frames.discretizer_edges is None


def test_the_trailing_rows_the_label_cannot_reach_are_dropped_and_counted(
    builder: TrainingDataBuilder,
    bar_repository: PostgresDailyBarRepository,
    seeded_symbol: int,
) -> None:
    """A silent drop would look like a shorter training set than the caller
    asked for, so the count is reported (S-6.17.3)."""
    _, sessions = seed_sessions(bar_repository, seeded_symbol, BAR_COUNT)
    version = version_for(
        LEARNER_KEY_RANDOM_FOREST, LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE, None
    )
    span_start = sessions[SPAN_START_INDEX]
    span_end = sessions[SPAN_END_INDEX]
    span_sessions = len(bar_repository.get_trading_days(span_start, span_end))

    frames = builder.build(version, span_start, span_end, fit_discretizer=True)

    assert frames.dropped_row_count == FORWARD_DAYS + EXECUTION_DELAY_DAYS
    assert frames.row_count == span_sessions - frames.dropped_row_count


def test_supplied_edges_produce_the_same_states_as_the_fitted_call(
    builder: TrainingDataBuilder,
    bar_repository: PostgresDailyBarRepository,
    seeded_symbol: int,
) -> None:
    """S-6.22.3: every trial of one search is scored against edges fitted once,
    so a candidate cannot be measured against a boundary its own rows chose."""
    _, sessions = seed_sessions(bar_repository, seeded_symbol, BAR_COUNT)
    version = version_for(LEARNER_KEY_Q_LEARNING, LABEL_BUILDER_KEY_DAILY_RETURN_REWARD, BIN_COUNT)
    span_start = sessions[SPAN_START_INDEX]
    span_end = sessions[SPAN_END_INDEX]

    fitted = builder.build(version, span_start, span_end, fit_discretizer=True)
    reused = builder.build(
        version,
        span_start,
        span_end,
        fit_discretizer=False,
        discretizer_edges=fitted.discretizer_edges,
    )

    assert fitted.features.shape == (fitted.row_count, 1)
    assert fitted.dropped_row_count == REWARD_HORIZON_BARS
    assert fitted.discretizer_edges is not None
    assert list(fitted.discretizer_edges) == list(FEATURE_COLUMNS)
    np.testing.assert_array_equal(reused.features, fitted.features)
    np.testing.assert_array_equal(reused.labels, fitted.labels)
