"""An adjustment-span repository that keeps what it was asked to record."""

from __future__ import annotations

from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord
from app.repositories.bar_adjustment_span_repository import BarAdjustmentSpanRepository

NO_SPANS = 0


class RecordingBarAdjustmentSpanRepository(BarAdjustmentSpanRepository):
    """Stands in for persistence where the subject is what coverage decides a
    fetched span's provenance is, not how a row reaches Postgres."""

    def __init__(self) -> None:
        self.spans: list[BarAdjustmentSpanRecord] = []

    def record_span(self, span: BarAdjustmentSpanRecord) -> None:
        self.spans.append(span)

    def get_latest_span(self, symbol_id: int) -> BarAdjustmentSpanRecord | None:
        recorded = [span for span in self.spans if span.symbol_id == symbol_id]
        if not recorded:
            return None
        return recorded[-1]

    def count_discontinuous_spans(self, symbol_id: int) -> int:
        return len(
            [
                span
                for span in self.spans
                if span.symbol_id == symbol_id and span.is_join_discontinuous
            ]
        )
