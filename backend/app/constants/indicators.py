"""Indicator warmup rules and the rule-builder preset thresholds (S-11.3).
Each indicator's own default and bounds are declared in its ParameterSpec
tuple in app/domain/indicators/<key>.py, built from the scalars here."""

from __future__ import annotations

from typing import Final

MINIMUM_WARMUP_BARS: Final = 30
MAX_INDICATOR_WINDOW: Final = 250
SPAN_WARMUP_MULTIPLIER: Final = 2

RSI_OVERBOUGHT: Final = 70
RSI_OVERSOLD: Final = 30
BOLLINGER_UPPER_BAND: Final = 1.0
BOLLINGER_LOWER_BAND: Final = -1.0
BOLLINGER_MEAN: Final = 0.0
MOMENTUM_THRESHOLD: Final = 0.05
PPO_TREND_CUTOFF: Final = 0.0
