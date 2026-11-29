"""Seed a long deterministic session history. Several cases need more bars
than the vendor fixture holds (a warmup plus an evaluation window), and they
need the calendar and the bars to agree, which is a foreign key in the
schema."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from app.repositories.bar_repository import BarRepository

FIRST_SESSION = "2020-01-01"
BASE_PRICE = 100.0
DRIFT_PER_BAR = 0.05
WAVE_AMPLITUDE = 4.0
WAVE_CYCLES = 6
VOLUME = 1_000_000


def synthetic_prices(bar_count: int) -> pd.DataFrame:
    index = pd.bdate_range(FIRST_SESSION, periods=bar_count)
    steps = np.linspace(0, WAVE_CYCLES * np.pi, bar_count)
    close = BASE_PRICE + DRIFT_PER_BAR * np.arange(bar_count) + WAVE_AMPLITUDE * np.sin(steps)
    return pd.DataFrame(
        {
            "open": close - 0.25,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": float(VOLUME),
        },
        index=index,
    )


def seed_sessions(
    bar_repository: BarRepository, symbol_id: int, bar_count: int
) -> tuple[pd.DataFrame, list[date]]:
    frame = synthetic_prices(bar_count)
    sessions = [timestamp.date() for timestamp in frame.index]
    bar_repository.insert_trading_days(sessions)
    bar_repository.upsert_bars(symbol_id, frame)
    return frame, sessions
