"""The three exportable datasets of a run (S-8.6, S-24.16).

One table of dataset name to the rows it reads, so a fourth dataset is one
entry and a new format is one registered exporter. The formula-injection
guard belongs to the exporter, not here (S-14).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Final

from app.constants.export import (
    DATASET_EQUITY_CURVE,
    DATASET_METRICS,
    DATASET_TRADES,
)
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.export_dataset import ExportDataset
from app.repositories.backtest_run_repository import BacktestRunRepository

EQUITY_COLUMNS: Final[tuple[str, ...]] = (
    "trade_date",
    "portfolio_value",
    "benchmark_value",
    "cash",
    "drawdown",
)
TRADE_COLUMNS: Final[tuple[str, ...]] = (
    "trade_date",
    "symbol",
    "side",
    "shares",
    "price",
    "cost_total",
    "cash_after",
    "position_after",
)
METRIC_COLUMNS: Final[tuple[str, ...]] = ("metric", "value", "benchmark_value")

DatasetBuilder = Callable[[BacktestRunRow, BacktestRunRepository], ExportDataset]


def _equity_curve(row: BacktestRunRow, runs: BacktestRunRepository) -> ExportDataset:
    points = runs.get_equity_curve(row.id or 0)
    return ExportDataset(
        name=DATASET_EQUITY_CURVE,
        columns=EQUITY_COLUMNS,
        rows=[
            (
                point.trade_date,
                point.portfolio_value,
                point.benchmark_value,
                point.cash,
                point.drawdown,
            )
            for point in points
        ],
    )


def _trades(row: BacktestRunRow, runs: BacktestRunRepository) -> ExportDataset:
    backtest_run_id = row.id or 0
    trades = runs.list_trades(backtest_run_id, runs.count_trades(backtest_run_id), 0)
    return ExportDataset(
        name=DATASET_TRADES,
        columns=TRADE_COLUMNS,
        rows=[
            (
                trade.trade_date,
                trade.symbol,
                trade.side,
                trade.shares,
                trade.price,
                trade.cost_total,
                trade.cash_after,
                trade.position_after,
            )
            for trade in trades
        ],
    )


def _metrics(row: BacktestRunRow, _runs: BacktestRunRepository) -> ExportDataset:
    return ExportDataset(
        name=DATASET_METRICS,
        columns=METRIC_COLUMNS,
        rows=[
            (name, value, row.benchmark_metrics.get(name)) for name, value in row.metrics.items()
        ],
    )


DATASET_BUILDERS: Final[Mapping[str, DatasetBuilder]] = {
    DATASET_EQUITY_CURVE: _equity_curve,
    DATASET_TRADES: _trades,
    DATASET_METRICS: _metrics,
}
