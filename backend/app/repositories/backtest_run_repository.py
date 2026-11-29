"""The backtest_runs table and its two child tables (S-6.16, S-7.7, S-7.8)."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.period_outcome import PeriodOutcome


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
