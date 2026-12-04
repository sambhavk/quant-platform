"""Adjustment-span provenance in Postgres. Explicit columns only;
no SELECT * and no SQL built by string formatting."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord
from app.models.orm.bar_adjustment_span import BarAdjustmentSpan
from app.repositories.bar_adjustment_span_repository import BarAdjustmentSpanRepository


class PostgresBarAdjustmentSpanRepository(BarAdjustmentSpanRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def record_span(self, span: BarAdjustmentSpanRecord) -> None:
        with self._session_factory() as session:
            session.execute(
                insert(BarAdjustmentSpan).values(
                    symbol_id=span.symbol_id,
                    vendor_key=span.vendor_key,
                    adjustment_basis=span.adjustment_basis,
                    span_start_date=span.span_start_date,
                    span_end_date=span.span_end_date,
                    fetched_at=span.fetched_at,
                    join_date=span.join_date,
                    join_close_before=_as_decimal(span.join_close_before),
                    join_close_after=_as_decimal(span.join_close_after),
                    is_join_discontinuous=span.is_join_discontinuous,
                )
            )
            session.commit()

    def get_latest_span(self, symbol_id: int) -> BarAdjustmentSpanRecord | None:
        with self._session_factory() as session:
            row = session.execute(
                select(
                    BarAdjustmentSpan.symbol_id,
                    BarAdjustmentSpan.vendor_key,
                    BarAdjustmentSpan.adjustment_basis,
                    BarAdjustmentSpan.span_start_date,
                    BarAdjustmentSpan.span_end_date,
                    BarAdjustmentSpan.fetched_at,
                    BarAdjustmentSpan.join_date,
                    BarAdjustmentSpan.join_close_before,
                    BarAdjustmentSpan.join_close_after,
                    BarAdjustmentSpan.is_join_discontinuous,
                )
                .where(BarAdjustmentSpan.symbol_id == symbol_id)
                .order_by(BarAdjustmentSpan.fetched_at.desc(), BarAdjustmentSpan.id.desc())
                .limit(1)
            ).first()
        if row is None:
            return None
        return BarAdjustmentSpanRecord(
            symbol_id=row.symbol_id,
            vendor_key=row.vendor_key,
            adjustment_basis=row.adjustment_basis,
            span_start_date=row.span_start_date,
            span_end_date=row.span_end_date,
            fetched_at=row.fetched_at,
            join_date=row.join_date,
            join_close_before=_as_float(row.join_close_before),
            join_close_after=_as_float(row.join_close_after),
            is_join_discontinuous=row.is_join_discontinuous,
        )

    def count_discontinuous_spans(self, symbol_id: int) -> int:
        with self._session_factory() as session:
            return int(
                session.execute(
                    select(func.count())
                    .select_from(BarAdjustmentSpan)
                    .where(
                        BarAdjustmentSpan.symbol_id == symbol_id,
                        BarAdjustmentSpan.is_join_discontinuous.is_(True),
                    )
                ).scalar_one()
            )


def _as_decimal(close: float | None) -> Decimal | None:
    return None if close is None else Decimal(str(close))


def _as_float(close: Decimal | None) -> float | None:
    return None if close is None else float(close)
