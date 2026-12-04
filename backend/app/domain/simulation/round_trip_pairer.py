"""Fill ledger in, closed round trips out.

FIFO per symbol against signed lots, which is what makes the three awkward
cases fall out of one loop: a short trip is a lot with a negative share
count, a partial close consumes part of the oldest lot, and a flip through
zero closes every open lot and then opens the remainder in the new
direction. An open position at the end of the walk is deliberately not
reported: a metric about closed trades must not count a position whose exit
price does not exist yet.

The charges of a fill are allocated to the trips it closes pro rata by
matched shares, so the net profits of all trips plus the charges still on
open lots add up to the run's total cost.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd

from app.constants.simulation import (
    TRADE_LOG_COLUMN_COST_TOTAL,
    TRADE_LOG_COLUMN_PRICE,
    TRADE_LOG_COLUMN_SHARES,
    TRADE_LOG_COLUMN_SIDE,
    TRADE_LOG_COLUMN_SYMBOL,
    TRADE_LOG_COLUMN_TRADE_DATE,
    TRADE_SIDE_BUY,
)
from app.constants.trade_activity import (
    LONG_SIGN,
    ROUND_TRIP_DIRECTION_LONG,
    ROUND_TRIP_DIRECTION_SHORT,
    SHORT_SIGN,
)
from app.domain.simulation.money import to_money
from app.domain.simulation.round_trip import RoundTrip

FLAT = 0


@dataclass(frozen=True, slots=True)
class _Fill:
    symbol: str
    trade_date: date
    signed_shares: int
    price: Decimal
    cost_per_share: Decimal


@dataclass(slots=True)
class _OpenLot:
    trade_date: date
    signed_shares: int
    price: Decimal
    cost_per_share: Decimal


class RoundTripPairer:
    def pair(self, trade_log: pd.DataFrame) -> tuple[RoundTrip, ...]:
        open_lots: dict[str, deque[_OpenLot]] = defaultdict(deque)
        round_trips: list[RoundTrip] = []
        for fill in self._fills(trade_log):
            self._absorb(fill, open_lots[fill.symbol], round_trips)
        return tuple(round_trips)

    def _absorb(self, fill: _Fill, lots: deque[_OpenLot], round_trips: list[RoundTrip]) -> None:
        remaining = fill.signed_shares
        while remaining != FLAT and lots and self._is_closing(lots[0], remaining):
            lot = lots[0]
            matched = min(abs(remaining), abs(lot.signed_shares))
            round_trips.append(self._close(lot, fill, matched))
            lot.signed_shares -= self._sign(lot.signed_shares) * matched
            if lot.signed_shares == FLAT:
                lots.popleft()
            remaining -= self._sign(remaining) * matched
        if remaining != FLAT:
            lots.append(
                _OpenLot(
                    trade_date=fill.trade_date,
                    signed_shares=remaining,
                    price=fill.price,
                    cost_per_share=fill.cost_per_share,
                )
            )

    def _close(self, lot: _OpenLot, fill: _Fill, matched: int) -> RoundTrip:
        sign = self._sign(lot.signed_shares)
        shares = Decimal(matched)
        gross_profit = (fill.price - lot.price) * shares * Decimal(sign)
        costs = shares * (lot.cost_per_share + fill.cost_per_share)
        return RoundTrip(
            symbol=fill.symbol,
            direction=(
                ROUND_TRIP_DIRECTION_LONG if sign == LONG_SIGN else ROUND_TRIP_DIRECTION_SHORT
            ),
            shares=matched,
            entry_date=lot.trade_date,
            exit_date=fill.trade_date,
            entry_price=lot.price,
            exit_price=fill.price,
            cost_basis=shares * lot.price,
            gross_profit=gross_profit,
            costs=costs,
            net_profit=gross_profit - costs,
        )

    def _fills(self, trade_log: pd.DataFrame) -> list[_Fill]:
        return [self._fill_of(row) for _, row in trade_log.iterrows()]

    def _fill_of(self, row: pd.Series) -> _Fill:
        shares = int(row[TRADE_LOG_COLUMN_SHARES])
        sign = LONG_SIGN if row[TRADE_LOG_COLUMN_SIDE] == TRADE_SIDE_BUY else SHORT_SIGN
        return _Fill(
            symbol=str(row[TRADE_LOG_COLUMN_SYMBOL]),
            trade_date=row[TRADE_LOG_COLUMN_TRADE_DATE],
            signed_shares=sign * shares,
            price=to_money(row[TRADE_LOG_COLUMN_PRICE]),
            cost_per_share=to_money(row[TRADE_LOG_COLUMN_COST_TOTAL]) / Decimal(shares),
        )

    def _is_closing(self, lot: _OpenLot, remaining: int) -> bool:
        return self._sign(lot.signed_shares) != self._sign(remaining)

    def _sign(self, signed_shares: int) -> int:
        return LONG_SIGN if signed_shares > FLAT else SHORT_SIGN
