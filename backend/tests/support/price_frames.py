"""Fixture loading shared by unit and integration tests. The fixture files are
the only vendor-shaped data in the suite, so no test invents a frame shape."""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import pandas as pd

from app.constants.market import DATE_INDEX_NAME, PRICE_COLUMNS

FIXTURE_DIR_ENV = "QP_TEST_FIXTURE_DIR"
DEFAULT_FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures"
RELIANCE_60D = "yf_reliance_60d.json"
RELIANCE_60D_HIGH_BELOW_LOW = "yf_reliance_60d_high_below_low.json"


def fixture_dir() -> Path:
    return Path(os.environ.get(FIXTURE_DIR_ENV, str(DEFAULT_FIXTURE_DIR)))


def load_price_frame(file_name: str) -> pd.DataFrame:
    rows = json.loads((fixture_dir() / file_name).read_text())
    frame = pd.DataFrame(rows)
    frame[DATE_INDEX_NAME] = pd.to_datetime(frame[DATE_INDEX_NAME])
    frame = frame.set_index(DATE_INDEX_NAME).loc[:, list(PRICE_COLUMNS)]
    return frame.astype(float)


def as_vendor_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """The capitalized, MultiIndex-free shape yfinance.download returns."""
    renamed = frame.rename(columns={column: column.capitalize() for column in frame.columns})
    renamed.index.name = "Date"
    return renamed


def frame_dates(frame: pd.DataFrame) -> list[date]:
    return [timestamp.date() for timestamp in frame.index]
