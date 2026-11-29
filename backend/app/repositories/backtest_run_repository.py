"""The backtest_runs table and its two child tables (S-6.16, S-7.7, S-7.8)."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod

from app.constants.endpoints import RUN_SORT_KEY_CREATED_AT
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.equity_point_row import EquityPointRow
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.trade_row import TradeRow


class BacktestRunRepository(ABC):
    @abstractmethod
    def save_period(self, header: BacktestRunRow, outcome: PeriodOutcome) -> int:
        """Writes the run row, its equity curve and its trade log in one
        transaction, and returns the run id. One transaction per period, so a
        failure in the third period leaves the first two readable rather than
        rolling back work the user can use."""

    @abstractmethod
    def get(self, backtest_run_id: int) -> BacktestRunRow: ...

    @abstractmethod
    def list_by_group(self, run_group_id: uuid.UUID) -> tuple[BacktestRunRow, ...]: ...

    @abstractmethod
    def get_many(self, backtest_run_ids: tuple[int, ...]) -> tuple[BacktestRunRow, ...]:
        """The runs a comparison was asked for, in the order the ids arrived.
        Raises RunNotFoundError when one of them resolves to no row."""

    @abstractmethod
    def list_runs(
        self,
        limit: int,
        offset: int,
        strategy_id: int | None = None,
        period: str | None = None,
        order_by: str = RUN_SORT_KEY_CREATED_AT,
    ) -> tuple[BacktestRunRow, ...]:
        """Descending by `order_by`, which the caller has already checked is a
        sortable key: the repository maps it to a column and never builds SQL
        from the string."""

    @abstractmethod
    def count_runs(self, strategy_id: int | None = None, period: str | None = None) -> int: ...

    @abstractmethod
    def get_equity_curve(self, backtest_run_id: int) -> tuple[EquityPointRow, ...]:
        """Ascending by trade date."""

    @abstractmethod
    def list_trades(
        self, backtest_run_id: int, limit: int, offset: int
    ) -> tuple[TradeRow, ...]: ...

    @abstractmethod
    def count_trades(self, backtest_run_id: int) -> int: ...
