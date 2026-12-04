"""Price-adjustment basis constants.

yfinance returns prices adjusted as of the moment they are fetched. Coverage
only ever fetches spans outside the stored first and last date, so a stored
span is never re-fetched: after a split or a large dividend the newly appended
bars sit on the new basis while the older stored bars keep the old one. Each
half is internally consistent and the two together are not - the join carries a
price step and a return that never happened, and nothing can tell that from the
bars alone.

So the basis and the fetch time are recorded per fetched span, and the one
session that both spans contain is read before and after the write. That
session is the only place the two bases can be compared directly.
"""

from __future__ import annotations

from typing import Final

ADJUSTMENT_BASIS_AUTO_ADJUSTED: Final = "auto_adjusted"
ADJUSTMENT_BASIS_AS_TRADED: Final = "as_traded"
# What a vendor adapter that has not declared its basis reads back as. Never
# written for a span fetched by an adapter that declares one.
ADJUSTMENT_BASIS_UNKNOWN: Final = "unknown"
ADJUSTMENT_BASES: Final[tuple[str, ...]] = (
    ADJUSTMENT_BASIS_AUTO_ADJUSTED,
    ADJUSTMENT_BASIS_AS_TRADED,
    ADJUSTMENT_BASIS_UNKNOWN,
)

# The same session re-fetched under the same basis comes back at the same
# close; rounding into Numeric(18, 6) is the only honest source of difference,
# and on a price of any realistic size that is orders of magnitude below this.
# A relative gap wider than this is a re-adjustment, not arithmetic - loose
# enough to ignore rounding, tight enough to catch a dividend as well as a
# split.
JOIN_BASIS_TOLERANCE: Final = 1e-6

# Logged when the join session's close moves between the stored basis and the
# freshly fetched one: every bar older than the join is now on a stale basis.
ADJUSTMENT_BASIS_CHANGED: Final = "market_data.adjustment_basis_changed"
