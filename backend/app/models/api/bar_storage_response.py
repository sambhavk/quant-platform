"""One row of the Storage tab's bar list (S-25.2 G-6)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.bar_storage_row import BarStorageRow


class BarStorageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol_id: int
    symbol: str
    session_count: int
    estimated_bytes: int
    first_date: date | None = None
    last_date: date | None = None
    used_by_strategy_count: int = 0

    @classmethod
    def from_row(cls, row: BarStorageRow) -> BarStorageResponse:
        return cls(
            symbol_id=row.symbol_id,
            symbol=row.symbol,
            session_count=row.session_count,
            estimated_bytes=row.estimated_bytes,
            first_date=row.first_date,
            last_date=row.last_date,
            used_by_strategy_count=row.used_by_strategy_count,
        )
