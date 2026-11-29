"""The venue facts an adapter is constructed with (S-6.0).

A frozen record rather than a read of Settings, so app/domain stays free of
app/config and an adapter is constructible in a unit test without an
environment.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExchangeSettings:
    calendar_source_symbol: str
    benchmark_symbol: str
    trading_days_per_year: int
