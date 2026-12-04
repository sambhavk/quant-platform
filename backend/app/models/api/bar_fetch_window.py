"""A span coverage has decided to fetch, and the session it joins onto.

The join session is what makes a basis change detectable: an extension window
deliberately ends on - rather than next to - the session already stored at that
edge, so that one session is fetched twice, once under each basis.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class BarFetchWindow:
    start_date: date
    end_date: date
    # None when the fetch joins onto nothing: a symbol's first span, a hole
    # inside the stored range, or an explicit full-history refetch.
    join_date: date | None
