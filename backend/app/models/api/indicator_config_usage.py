"""One strategy version's pin on one indicator configuration (S-25.2 G-1).

What the indicator detail screen's Strategies tab lists. Whether the pin is
behind the active configuration is not stored here: the repository does not
know which configuration is active, so the service decides it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class IndicatorConfigUsage:
    strategy_id: int
    strategy_name: str
    strategy_kind: str
    strategy_version_id: int
    strategy_version_number: int
    indicator_config_id: int
    indicator_config_version_number: int
    parameters: dict[str, Any]
    column_name: str
