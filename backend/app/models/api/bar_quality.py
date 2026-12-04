"""How much of one window's stored history is real."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BarQuality:
    """The three counts a reader needs to judge a window, and never fewer.

    `session_count` is what the calendar says the window contains, `bar_count`
    what is stored for it, and `filled_bar_count` how many of those rows are
    carried from an earlier real close rather than fetched. Any two of them
    without the third can be read as reassuring when they are not: a window
    with a bar per session looks complete until the carried rows are counted,
    and a carried-row count on its own says nothing about how long the window
    was.
    """

    session_count: int
    bar_count: int
    filled_bar_count: int

    @property
    def real_bar_count(self) -> int:
        return self.bar_count - self.filled_bar_count
