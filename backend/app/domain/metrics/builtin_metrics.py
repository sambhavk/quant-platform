"""The single call site that populates MetricRegistry. A Sortino, Calmar or
turnover metric is one import and one register call here."""

from __future__ import annotations

from app.domain.metrics.calculators.average_daily_return import AverageDailyReturnCalculator
from app.domain.metrics.calculators.cumulative_return import CumulativeReturnCalculator
from app.domain.metrics.calculators.exposure import ExposureCalculator
from app.domain.metrics.calculators.final_value import FinalValueCalculator
from app.domain.metrics.calculators.hit_rate import HitRateCalculator
from app.domain.metrics.calculators.maximum_drawdown import MaximumDrawdownCalculator
from app.domain.metrics.calculators.sharpe_ratio import SharpeRatioCalculator
from app.domain.metrics.calculators.std_daily_return import StdDailyReturnCalculator
from app.domain.metrics.calculators.trade_count import TradeCountCalculator
from app.domain.metrics.calculators.turnover import TurnoverCalculator
from app.domain.metrics.metric_registry import MetricRegistry


def register_builtin_metrics(registry: MetricRegistry) -> None:
    registry.register(CumulativeReturnCalculator())
    registry.register(AverageDailyReturnCalculator())
    registry.register(StdDailyReturnCalculator())
    registry.register(SharpeRatioCalculator())
    registry.register(MaximumDrawdownCalculator())
    registry.register(FinalValueCalculator())
    registry.register(TradeCountCalculator())
    registry.register(ExposureCalculator())
    registry.register(TurnoverCalculator())
    registry.register(HitRateCalculator())
