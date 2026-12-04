"""Which symbol a run summary says its benchmark was computed on.

A run can trade a single share and be benchmarked on an index, so the summary
has to carry the frozen symbol rather than let a reader infer it from the
traded one. A run written before the frozen config was kept carries nothing:
substituting the traded symbol there would be the same false claim.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import uuid4

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.run_summary_response import RunSummaryResponse

RUN_ID = 11
TRADED_SYMBOL = "RELIANCE"
INDEX_SYMBOL = "^NSEI"
FIRST_SESSION = date(2024, 1, 1)

FROZEN_CONFIG = {
    "round_lot": 1,
    "execution_delay_sessions": 1,
    "impact_model_key": "fixed_fraction",
    "impact_model_parameters": {},
    "benchmark_symbol": INDEX_SYMBOL,
    "indicator_config_ids": [],
    "trained_model_sha256": None,
}


def _row(simulation_config: dict[str, object]) -> BacktestRunRow:
    return BacktestRunRow(
        run_group_id=uuid4(),
        strategy_version_id=1,
        period="test",
        start_date=FIRST_SESSION,
        end_date=FIRST_SESSION,
        starting_capital=Decimal("100000"),
        exchange_id=1,
        timeframe="1d",
        cost_model_key="india_equity",
        cost_model_config={},
        impact_model_key="fixed_fraction",
        position_sizer_key="fixed_capital_fraction",
        benchmark_policy_key="buy_and_hold",
        seed=1,
        id=RUN_ID,
        symbol=TRADED_SYMBOL,
        simulation_config=simulation_config,
    )


def test_summary_reports_the_frozen_benchmark_symbol_not_the_traded_one() -> None:
    summary = RunSummaryResponse.from_row(_row(FROZEN_CONFIG))

    assert summary.benchmark_symbol == INDEX_SYMBOL
    assert summary.symbol == TRADED_SYMBOL


def test_summary_reports_no_benchmark_symbol_without_a_frozen_config() -> None:
    summary = RunSummaryResponse.from_row(_row({}))

    assert summary.benchmark_symbol is None
    assert summary.symbol == TRADED_SYMBOL
