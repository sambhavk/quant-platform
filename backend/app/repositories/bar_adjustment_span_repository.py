"""Persistence for the adjustment provenance of fetched bar spans."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord


class BarAdjustmentSpanRepository(ABC):
    @abstractmethod
    def record_span(self, span: BarAdjustmentSpanRecord) -> None:
        """Append one span's basis and fetch time. Append-only: a past fetch
        is never rewritten."""

    @abstractmethod
    def get_latest_span(self, symbol_id: int) -> BarAdjustmentSpanRecord | None:
        """The most recently fetched span of that symbol, or None when no span
        was ever recorded - which is what every bar written before this table
        existed reads back as, and must be reported as absent rather than as a
        basis."""

    @abstractmethod
    def count_discontinuous_spans(self, symbol_id: int) -> int:
        """How many of that symbol's recorded joins moved the close. Non-zero
        means the stored history spans more than one adjustment basis and only
        an explicit full-history refetch can put it on one."""
