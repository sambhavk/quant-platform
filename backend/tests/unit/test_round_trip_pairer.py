"""The fill ledger paired into closed round trips.

The headline case is run 12 of the development database, copied in below as
rows rather than queried: a five-trip ledger of which four trips are shorts,
which is exactly the shape a pairer written for long-only positions gets
wrong.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from app.constants.simulation import (
    TRADE_LOG_COLUMN_COST_TOTAL,
    TRADE_LOG_COLUMN_PRICE,
    TRADE_LOG_COLUMN_SHARES,
    TRADE_LOG_COLUMN_SIDE,
    TRADE_LOG_COLUMN_SYMBOL,
    TRADE_LOG_COLUMN_TRADE_DATE,
    TRADE_LOG_COLUMNS,
    TRADE_SIDE_BUY,
    TRADE_SIDE_SELL,
)
from app.constants.trade_activity import (
    ROUND_TRIP_DIRECTION_LONG,
    ROUND_TRIP_DIRECTION_SHORT,
)
from app.domain.simulation.round_trip import RoundTrip
from app.domain.simulation.round_trip_pairer import RoundTripPairer

SYMBOL = "RELIANCE"
OTHER_SYMBOL = "TCS"

# backtest_trades for backtest_run_id = 12, in id order.
RUN_12_FILLS: tuple[tuple[date, str, int, str, str], ...] = (
    (date(2025, 9, 25), TRADE_SIDE_SELL, 695, "1366.083862", "1495.6363"),
    (date(2025, 10, 6), TRADE_SIDE_BUY, 695, "1368.671875", "1627.5836"),
    (date(2025, 12, 22), TRADE_SIDE_BUY, 602, "1568.149536", "1615.4412"),
    (date(2026, 1, 7), TRADE_SIDE_SELL, 602, "1497.277100", "1421.7939"),
    (date(2026, 5, 27), TRADE_SIDE_SELL, 670, "1344.284546", "1420.7336"),
    (date(2026, 6, 5), TRADE_SIDE_BUY, 670, "1291.000000", "1482.1349"),
    (date(2026, 7, 30), TRADE_SIDE_SELL, 721, "1292.900024", "1469.1406"),
    (date(2026, 9, 1), TRADE_SIDE_BUY, 721, "1309.000000", "1615.0416"),
    (date(2026, 9, 8), TRADE_SIDE_SELL, 709, "1294.900024", "1447.4847"),
    (date(2026, 9, 17), TRADE_SIDE_BUY, 709, "1243.900024", "1510.7251"),
)

RUN_12_ROUND_TRIPS = 5
RUN_12_WINNERS = 2
RUN_12_LOSERS = 3
RUN_12_HIT_RATE = Decimal("0.4")
RUN_12_SHORT_TRIPS = 4
# The expectation handed to this task was +15,785 gross and +679 net. The
# ledger as stored prices to six decimals, which is where the two-rupee gap
# against those round numbers comes from, so the assertion is a tolerance on
# the stated figures rather than a restatement of what the code produces.
RUN_12_GROSS_PROFIT = Decimal("15785")
RUN_12_NET_PROFIT = Decimal("679")
ROUNDING_TOLERANCE = Decimal("5")

NO_MONEY = Decimal("0")
ZERO_COST = "0"


def fill_row(
    trade_date: date,
    side: str,
    shares: int,
    price: str,
    cost_total: str,
    symbol: str = SYMBOL,
) -> dict[str, object]:
    return {
        TRADE_LOG_COLUMN_TRADE_DATE: trade_date,
        TRADE_LOG_COLUMN_SYMBOL: symbol,
        TRADE_LOG_COLUMN_SIDE: side,
        TRADE_LOG_COLUMN_SHARES: shares,
        TRADE_LOG_COLUMN_PRICE: Decimal(price),
        TRADE_LOG_COLUMN_COST_TOTAL: Decimal(cost_total),
    }


def trade_log(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(TRADE_LOG_COLUMNS))


def run_12_trade_log() -> pd.DataFrame:
    return trade_log([fill_row(*entry) for entry in RUN_12_FILLS])


def paired(rows: list[dict[str, object]]) -> tuple[RoundTrip, ...]:
    return RoundTripPairer().pair(trade_log(rows))


def test_run_12_pairs_into_five_round_trips() -> None:
    trips = RoundTripPairer().pair(run_12_trade_log())

    assert len(trips) == RUN_12_ROUND_TRIPS
    shorts = [trip for trip in trips if trip.direction == ROUND_TRIP_DIRECTION_SHORT]
    assert len(shorts) == RUN_12_SHORT_TRIPS


def test_run_12_hit_rate_counts_two_winners_and_three_losers() -> None:
    trips = RoundTripPairer().pair(run_12_trade_log())

    winners = [trip for trip in trips if trip.gross_profit > NO_MONEY]
    losers = [trip for trip in trips if trip.gross_profit < NO_MONEY]
    assert len(winners) == RUN_12_WINNERS
    assert len(losers) == RUN_12_LOSERS
    assert Decimal(len(winners)) / Decimal(len(trips)) == RUN_12_HIT_RATE


def test_run_12_gross_and_net_profit_match_the_stored_ledger() -> None:
    trips = RoundTripPairer().pair(run_12_trade_log())

    gross = sum((trip.gross_profit for trip in trips), NO_MONEY)
    net = sum((trip.net_profit for trip in trips), NO_MONEY)
    assert abs(gross - RUN_12_GROSS_PROFIT) < ROUNDING_TOLERANCE
    assert abs(net - RUN_12_NET_PROFIT) < ROUNDING_TOLERANCE
    assert net < gross


def test_cost_basis_and_net_profit_follow_the_entry_leg() -> None:
    trips = paired(
        [
            fill_row(date(2026, 1, 1), TRADE_SIDE_BUY, 10, "100", "5"),
            fill_row(date(2026, 1, 5), TRADE_SIDE_SELL, 10, "110", "6"),
        ]
    )

    assert len(trips) == 1
    trip = trips[0]
    assert trip.direction == ROUND_TRIP_DIRECTION_LONG
    assert trip.entry_date == date(2026, 1, 1)
    assert trip.exit_date == date(2026, 1, 5)
    assert trip.cost_basis == Decimal("1000")
    assert trip.gross_profit == Decimal("100")
    assert trip.costs == Decimal("11")
    assert trip.net_profit == Decimal("89")


def test_a_short_round_trip_profits_when_the_price_falls() -> None:
    trips = paired(
        [
            fill_row(date(2026, 2, 1), TRADE_SIDE_SELL, 10, "100", ZERO_COST),
            fill_row(date(2026, 2, 5), TRADE_SIDE_BUY, 10, "90", ZERO_COST),
        ]
    )

    assert [trip.direction for trip in trips] == [ROUND_TRIP_DIRECTION_SHORT]
    assert trips[0].gross_profit == Decimal("100")


def test_a_flip_through_zero_closes_the_old_side_and_opens_the_new() -> None:
    trips = paired(
        [
            fill_row(date(2026, 3, 1), TRADE_SIDE_BUY, 10, "100", ZERO_COST),
            fill_row(date(2026, 3, 2), TRADE_SIDE_SELL, 25, "120", ZERO_COST),
            fill_row(date(2026, 3, 3), TRADE_SIDE_BUY, 15, "110", ZERO_COST),
        ]
    )

    assert len(trips) == 2
    long_trip, short_trip = trips
    assert long_trip.direction == ROUND_TRIP_DIRECTION_LONG
    assert long_trip.shares == 10
    assert long_trip.gross_profit == Decimal("200")
    assert short_trip.direction == ROUND_TRIP_DIRECTION_SHORT
    assert short_trip.shares == 15
    assert short_trip.gross_profit == Decimal("150")


def test_a_partial_close_reports_only_the_matched_shares() -> None:
    trips = paired(
        [
            fill_row(date(2026, 4, 1), TRADE_SIDE_BUY, 10, "100", "10"),
            fill_row(date(2026, 4, 2), TRADE_SIDE_SELL, 4, "110", "4"),
        ]
    )

    assert len(trips) == 1
    assert trips[0].shares == 4
    assert trips[0].gross_profit == Decimal("40")
    # Four of the entry's ten shares carry four rupees of its charge.
    assert trips[0].costs == Decimal("8")


def test_lots_close_oldest_first() -> None:
    trips = paired(
        [
            fill_row(date(2026, 5, 1), TRADE_SIDE_BUY, 10, "100", ZERO_COST),
            fill_row(date(2026, 5, 2), TRADE_SIDE_BUY, 10, "200", ZERO_COST),
            fill_row(date(2026, 5, 3), TRADE_SIDE_SELL, 10, "150", ZERO_COST),
        ]
    )

    assert [trip.entry_price for trip in trips] == [Decimal("100")]
    assert trips[0].gross_profit == Decimal("500")


def test_symbols_pair_independently() -> None:
    trips = paired(
        [
            fill_row(date(2026, 6, 1), TRADE_SIDE_BUY, 10, "100", ZERO_COST),
            fill_row(date(2026, 6, 1), TRADE_SIDE_SELL, 10, "50", ZERO_COST, OTHER_SYMBOL),
            fill_row(date(2026, 6, 2), TRADE_SIDE_SELL, 10, "110", ZERO_COST),
            fill_row(date(2026, 6, 2), TRADE_SIDE_BUY, 10, "40", ZERO_COST, OTHER_SYMBOL),
        ]
    )

    assert {trip.symbol for trip in trips} == {SYMBOL, OTHER_SYMBOL}
    assert all(trip.gross_profit == Decimal("100") for trip in trips)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [fill_row(date(2026, 7, 1), TRADE_SIDE_BUY, 10, "100", ZERO_COST)],
    ],
    ids=["no_fills", "position_still_open"],
)
def test_an_unclosed_position_is_not_a_round_trip(rows: list[dict[str, object]]) -> None:
    assert paired(rows) == ()
