"""BarRepositoryRegistry (S-24.3), keyed by Timeframe. Intraday support is one
new repository plus one registration line and one migration, with no change to
any caller."""

from __future__ import annotations

from app.domain.market.timeframe import Timeframe
from app.exceptions.unsupported_timeframe_error import UnsupportedTimeframeError
from app.repositories.bar_repository import BarRepository


class BarRepositoryRegistry:
    def __init__(self) -> None:
        self._repositories: dict[Timeframe, BarRepository] = {}

    def register(self, repository: BarRepository) -> None:
        self._repositories[repository.timeframe] = repository

    def get(self, timeframe: Timeframe) -> BarRepository:
        try:
            return self._repositories[timeframe]
        except KeyError:
            raise UnsupportedTimeframeError(details={"timeframe": str(timeframe)}) from None

    def all(self) -> tuple[BarRepository, ...]:
        return tuple(self._repositories.values())
