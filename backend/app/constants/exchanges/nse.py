"""Literals of the National Stock Exchange of India, read only by
NseExchangeAdapter (S-11.2). A second venue adds a sibling module and touches
nothing else, which is the test of R-18 at the constants layer."""

from __future__ import annotations

from typing import Final

NSE_KEY: Final = "NSE"
NSE_LABEL: Final = "National Stock Exchange of India"
NSE_CURRENCY_CODE: Final = "INR"
NSE_TIMEZONE_NAME: Final = "Asia/Kolkata"
NSE_VENDOR_SYMBOL_SUFFIX: Final = ".NS"
NSE_SYMBOL_PATTERN: Final = r"^[A-Z0-9][A-Z0-9&\-]{0,19}$"
NSE_INDEX_SYMBOL_PATTERN: Final = r"^\^[A-Z0-9]{1,15}$"
