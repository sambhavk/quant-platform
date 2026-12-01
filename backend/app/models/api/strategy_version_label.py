"""How a strategy version is named on screen (S-25.2 G-6).

The Jobs screen prints "Momentum tree, Reliance v8" rather than a version id,
and so does anything else that has to say which version a row is about. Three
fields rather than a formatted string, because the template belongs to the
caller and not to a repository.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StrategyVersionLabel:
    strategy_version_id: int
    strategy_name: str
    symbol: str
    version_number: int
