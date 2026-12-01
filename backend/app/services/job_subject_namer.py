"""Names what each job on the Jobs screen is about (S-25.2 G-6).

A job row stores a type and a payload, and the screen prints "Momentum tree,
Reliance v8" or "RELIANCE - 2024-01-10 to 2024-03-01". The payload holds ids
and the screen needs names, so something has to join them - once per page,
not once per row, which is why this takes the whole page.

Which payload field a type carries is the type's own business, so a type that
names neither a version nor a symbol simply has no subject rather than a
made-up one.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.constants.jobs import (
    DELETED_SYMBOL_PLACEHOLDER,
    JOB_SUBJECT_BAR_FETCH,
    JOB_SUBJECT_CALENDAR,
    JOB_SUBJECT_VERSION,
    PAYLOAD_FIELD_END_DATE,
    PAYLOAD_FIELD_START_DATE,
    PAYLOAD_FIELD_STRATEGY_VERSION_ID,
    PAYLOAD_FIELD_SYMBOL_IDS,
    SUBJECT_SYMBOL_SEPARATOR,
)
from app.models.api.job_record import JobRecord
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.symbol_repository import SymbolRepository


def _is_identifier(value: object) -> bool:
    """A payload is JSON, where `true` is an integer as far as `isinstance`
    is concerned - and `strategy_version_id: true` would name version 1."""
    return isinstance(value, int) and not isinstance(value, bool)


class JobSubjectNamer:
    def __init__(
        self,
        strategy_read_repository: StrategyReadRepository,
        symbol_repository: SymbolRepository,
    ) -> None:
        self._strategy_read_repository = strategy_read_repository
        self._symbol_repository = symbol_repository

    def name_all(self, records: Sequence[JobRecord]) -> dict[int, str]:
        """The subject of every job on the page, keyed by job id. Jobs with no
        subject are absent rather than present as an empty string."""
        labels = self._strategy_read_repository.list_version_labels(
            [
                version_id
                for record in records
                if (version_id := self._version_id(record)) is not None
            ]
        )
        tickers = self._symbol_repository.list_tickers(
            [symbol_id for record in records for symbol_id in self._symbol_ids(record)]
        )
        subjects: dict[int, str] = {}
        for record in records:
            version_id = self._version_id(record)
            label = None if version_id is None else labels.get(version_id)
            if label is not None:
                subjects[record.id] = JOB_SUBJECT_VERSION.format(
                    strategy_name=label.strategy_name,
                    symbol=label.symbol,
                    version_number=label.version_number,
                )
                continue
            span = self._fetch_subject(record, tickers)
            if span is not None:
                subjects[record.id] = span
        return subjects

    @staticmethod
    def _version_id(record: JobRecord) -> int | None:
        value = record.payload.get(PAYLOAD_FIELD_STRATEGY_VERSION_ID)
        return value if _is_identifier(value) else None

    @staticmethod
    def _symbol_ids(record: JobRecord) -> list[int]:
        value = record.payload.get(PAYLOAD_FIELD_SYMBOL_IDS)
        return [one for one in value if _is_identifier(one)] if isinstance(value, list) else []

    def _fetch_subject(self, record: JobRecord, tickers: dict[int, str]) -> str | None:
        """A fetch names ids and a span; the screen prints tickers and the
        span. A fetch with no symbols at all is a calendar sync, which is what
        it is named after rather than being left blank."""
        start_date = record.payload.get(PAYLOAD_FIELD_START_DATE)
        end_date = record.payload.get(PAYLOAD_FIELD_END_DATE)
        if not (start_date and end_date):
            return None
        symbol_ids = self._symbol_ids(record)
        if not symbol_ids:
            # Decided by the payload, not by what resolved: a fetch whose
            # symbols have since been deleted is still a bar fetch, and
            # calling it a calendar sync would name the wrong thing.
            return JOB_SUBJECT_CALENDAR.format(start_date=start_date, end_date=end_date)
        return JOB_SUBJECT_BAR_FETCH.format(
            symbols=SUBJECT_SYMBOL_SEPARATOR.join(
                tickers.get(one, DELETED_SYMBOL_PLACEHOLDER) for one in symbol_ids
            ),
            start_date=start_date,
            end_date=end_date,
        )
