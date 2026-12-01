"""The curves of a comparison, laid on one axis (S-25.2 G-8).

Named fields rather than a four-tuple, because two of them are lists of
different things in the same position, and only one of the two axes is filled:
which one is what the caller asked to align on.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True, slots=True)
class LaidComparisonCurves:
    series: dict[str, list[float | None]]
    benchmark_series: dict[str, list[float | None]]
    dates: list[date] = field(default_factory=list)
    ordinals: list[int] = field(default_factory=list)
