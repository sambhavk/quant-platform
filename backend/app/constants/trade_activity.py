"""Round-trip and activity-aggregate shapes.

The simulator pairs its own fill ledger into round trips, so the direction
labels and the field names of the aggregate belong beside the other
simulation constants rather than inside whichever metric reads them.
"""

from __future__ import annotations

from typing import Final

ROUND_TRIP_DIRECTION_LONG: Final = "long"
ROUND_TRIP_DIRECTION_SHORT: Final = "short"
ROUND_TRIP_DIRECTIONS: Final[tuple[str, ...]] = (
    ROUND_TRIP_DIRECTION_LONG,
    ROUND_TRIP_DIRECTION_SHORT,
)

# A fill's signed share count: positive bought, negative sold.
LONG_SIGN: Final = 1
SHORT_SIGN: Final = -1
