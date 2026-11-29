"""Turn a strategy version and a date span into fitted-ready arrays (S-6.17).

It decides nothing about hyperparameters and writes nothing: the search calls
it once per span (S-6.22.3) and the confirmed fit calls it once over training
plus validation (S-6.24), so every trial of one search is fitted on identical
features.

The discretizer is the part worth reading twice. With fit_discretizer=False the
caller's edges are reinstated rather than refitted, because a candidate scored
against edges its own rows helped choose is scored against a boundary it
already knows - which is look-ahead by another route (S-6.22.3).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from typing import Any, Final

import numpy
import pandas as pd

from app.constants.simulation import DEFAULT_IMPACT_FRACTION
from app.domain.indicators.parameter_spec import ParameterValue
from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.labeling.label_builder import LabelBuilder
from app.domain.learners.learner_registry import LearnerRegistry
from app.exceptions.discretizer_required_error import DiscretizerRequiredError
from app.exceptions.unfitted_discretizer_error import UnfittedDiscretizerError
from app.models.api.label_result import LabelResult
from app.models.api.ml_strategy_config import MLStrategyConfig
from app.models.api.resolved_parameter import ResolvedParameter
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.api.training_frames import TrainingFrames
from app.repositories.bar_repository import BarRepository
from app.services.indicator_service import IndicatorService
from app.services.indicator_spec_assembler import assemble_indicator_specs
from app.services.trading_calendar_service import TradingCalendarService

LabelBuilderFactory = Callable[[str, Mapping[str, ParameterValue]], LabelBuilder]
DiscretizerFactory = Callable[[int], FeatureDiscretizer]

DEFAULT_IMPACT: Final = float(DEFAULT_IMPACT_FRACTION)
STATE_FEATURE_COLUMNS: Final = 1


class TrainingDataBuilder:
    def __init__(
        self,
        indicator_service: IndicatorService,
        label_builder_factory: LabelBuilderFactory,
        discretizer_factory: DiscretizerFactory,
        calendar_service: TradingCalendarService,
        bar_repository: BarRepository,
        learner_registry: LearnerRegistry,
    ) -> None:
        self._indicator_service = indicator_service
        self._label_builder_factory = label_builder_factory
        self._discretizer_factory = discretizer_factory
        self._calendar_service = calendar_service
        self._bar_repository = bar_repository
        self._learner_registry = learner_registry

    def build(
        self,
        view: StrategyVersionView,
        span_start: date,
        span_end: date,
        fit_discretizer: bool,
        discretizer_edges: Mapping[str, numpy.ndarray] | None = None,
        impact: float = DEFAULT_IMPACT,
    ) -> TrainingFrames:
        self._calendar_service.assert_covers(span_start, span_end)
        config = MLStrategyConfig.model_validate(view.config)
        indicator_frame = self._indicator_service.build_indicator_frame(
            view.symbol,
            span_start,
            span_end,
            assemble_indicator_specs(config.indicators, view.resolved_parameters),
        )
        label_result = self._labels(config, view, span_start, span_end, impact)
        labels = label_result.labels
        kept = indicator_frame.index.intersection(labels.index)
        features, edges = self._features(
            config, indicator_frame.loc[kept], fit_discretizer, discretizer_edges
        )
        return TrainingFrames(
            features=features,
            labels=labels.loc[kept].to_numpy(dtype=float),
            feature_columns=config.feature_columns,
            discretizer_edges=edges,
            row_count=len(kept),
            dropped_row_count=len(indicator_frame.index) - len(kept),
            buy_threshold=label_result.buy_threshold,
            sell_threshold=label_result.sell_threshold,
        )

    def _labels(
        self,
        config: MLStrategyConfig,
        view: StrategyVersionView,
        span_start: date,
        span_end: date,
        impact: float,
    ) -> LabelResult:
        """The trailing rows whose forward label would read past span_end have
        no label and are dropped by the builder, which is what makes the span
        the caller asked for the span it gets (S-6.17.3)."""
        builder_key = config.label.label_builder_key
        label_builder = self._label_builder_factory(
            builder_key, self._resolved_values(view.resolved_parameters, builder_key)
        )
        prices = self._bar_repository.get_close_series(view.symbol, span_start, span_end)
        return label_builder.build(prices, impact)

    def _features(
        self,
        config: MLStrategyConfig,
        frame: pd.DataFrame,
        fit_discretizer: bool,
        discretizer_edges: Mapping[str, numpy.ndarray] | None,
    ) -> tuple[numpy.ndarray, dict[str, numpy.ndarray] | None]:
        definition = self._learner_registry.get(config.learner_key)
        if not definition.requires_discretized_features:
            return frame.to_numpy(dtype=float), None
        discretizer = self._discretizer_factory(self._bin_count(config))
        if fit_discretizer:
            discretizer.fit(frame)
        elif discretizer_edges is None:
            raise UnfittedDiscretizerError(details={"reason": "no_edges_supplied_for_reuse"})
        else:
            discretizer.restore(dict(discretizer_edges))
        states = discretizer.transform(frame).to_numpy(dtype=float)
        return states.reshape(-1, STATE_FEATURE_COLUMNS), discretizer.edges

    @staticmethod
    def _bin_count(config: MLStrategyConfig) -> int:
        """A family that needs states cannot be trained without the bin count
        that defines them, so the omission is refused rather than defaulted."""
        if config.discretization is None:
            raise DiscretizerRequiredError(details={"learner_key": config.learner_key})
        return config.discretization.bin_count

    @staticmethod
    def _resolved_values(
        resolved_parameters: Mapping[str, Any], owner_key: str
    ) -> dict[str, ParameterValue]:
        """The version's own provenance record is the only source of a
        parameter value: a catalog default changed later must not alter what a
        stored version means (R-9)."""
        owner: Mapping[str, Any] = resolved_parameters.get(owner_key, {})
        return {
            name: ResolvedParameter.model_validate(entry).value for name, entry in owner.items()
        }
