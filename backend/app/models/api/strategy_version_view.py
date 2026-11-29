"""One strategy version as the services that run it need to see it (S-6.16).

A read model rather than the ORM row: the orchestrator, the search service and
the fit service all need the version's dates and config together with the
parent strategy's kind and symbol and the symbol's exchange, and none of them
should be issuing joins or holding a session open while a backtest runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from app.models.api.period_set import PeriodSet


@dataclass(frozen=True, slots=True)
class StrategyVersionView:
    strategy_version_id: int
    strategy_id: int
    version_number: int
    kind: str
    config: dict[str, Any]
    resolved_parameters: dict[str, Any]
    allow_short: bool
    seed: int
    symbol_id: int
    symbol: str
    exchange_key: str
    exchange_id: int
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None

    @property
    def has_stored_periods(self) -> bool:
        return all(
            bound is not None
            for bound in (
                self.training_start,
                self.training_end,
                self.validation_start,
                self.validation_end,
            )
        )

    def period_set(self, test_start: date | None, test_end: date | None) -> PeriodSet:
        """The stored periods plus the window this run was asked for. Raises a
        validation error through Pydantic when the version has no stored
        periods, which is the manual-strategy case the caller must check
        first."""
        return PeriodSet(
            training_start=self.training_start,  # type: ignore[arg-type]
            training_end=self.training_end,  # type: ignore[arg-type]
            validation_start=self.validation_start,  # type: ignore[arg-type]
            validation_end=self.validation_end,  # type: ignore[arg-type]
            test_start=test_start,
            test_end=test_end,
        )
