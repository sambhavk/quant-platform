"""The per-bar core: an order source in, a daily value series out.

It walks the bars in order, applying each fill to the cash and holdings
ledger and marking the account at that bar's close. Charges come through the
CostModel seam, all money is Decimal, cash and short exposure are guarded,
and every fill is written to a structured trade log.

Where the orders come from is the OrderSource's business: a frame recorded
before the run, or a rule that sizes each order against the equity this walk
is tracking. The cash ledger lives only here either way.

A rejected order aborts the whole simulation rather than being skipped,
because a skipped order would make every reported metric describe a strategy
the user never defined.
"""

from __future__ import annotations

from collections.abc import Hashable
from decimal import Decimal
from typing import Any, cast

import pandas as pd

from app.constants.simulation import (
    ALLOW_NEGATIVE_CASH_DEFAULT,
    CASH_SERIES_NAME,
    PORTFOLIO_VALUE_SERIES_NAME,
    TRADE_LOG_COLUMN_CASH_AFTER,
    TRADE_LOG_COLUMN_COST_TOTAL,
    TRADE_LOG_COLUMN_POSITION_AFTER,
    TRADE_LOG_COLUMN_PRICE,
    TRADE_LOG_COLUMN_SHARES,
    TRADE_LOG_COLUMN_SIDE,
    TRADE_LOG_COLUMN_SYMBOL,
    TRADE_LOG_COLUMN_TRADE_DATE,
    TRADE_LOG_COLUMNS,
    TRADE_SIDE_BUY,
    TRADE_SIDE_SELL,
)
from app.domain.simulation.bar_order_context import BarOrderContext
from app.domain.simulation.cash_ledger import cash_after_trade
from app.domain.simulation.cost_model import CostModel, TradeSide
from app.domain.simulation.money import notional
from app.domain.simulation.order_source import OrderSource
from app.domain.simulation.recorded_order_source import RecordedOrderSource
from app.domain.simulation.round_trip_pairer import RoundTripPairer
from app.domain.simulation.simulation_activity import SimulationActivity
from app.exceptions.insufficient_cash_error import InsufficientCashError
from app.exceptions.short_not_allowed_error import ShortNotAllowedError
from app.exceptions.trade_price_missing_error import TradePriceMissingError
from app.models.api.simulation_result import SimulationResult

NO_DELTA = 0
FLAT_POSITION = 0
ZERO_MONEY = Decimal(0)


class PortfolioSimulator:
    def __init__(
        self,
        cost_model: CostModel,
        allow_short: bool,
        allow_negative_cash: bool = ALLOW_NEGATIVE_CASH_DEFAULT,
        round_trip_pairer: RoundTripPairer | None = None,
    ) -> None:
        self._cost_model = cost_model
        self._allow_short = allow_short
        self._allow_negative_cash = allow_negative_cash
        self._round_trip_pairer = round_trip_pairer or RoundTripPairer()

    def simulate(
        self, trades: pd.DataFrame, prices: pd.DataFrame, starting_capital: Decimal
    ) -> SimulationResult:
        """A share-delta frame decided before the run, such as the
        benchmark's single order."""
        return self.simulate_orders(RecordedOrderSource(trades), prices, starting_capital)

    def simulate_orders(
        self, orders: OrderSource, prices: pd.DataFrame, starting_capital: Decimal
    ) -> SimulationResult:
        symbols = orders.symbols
        self._require_priced_order_bars(orders, prices)
        cash = starting_capital
        holdings = dict.fromkeys(symbols, FLAT_POSITION)
        total_cost = ZERO_MONEY
        trade_rows: list[dict[str, Any]] = []
        values: list[float] = []
        cash_history: list[float] = []
        holdings_history: list[dict[str, int]] = []
        traded_notional = ZERO_MONEY
        equity_total = ZERO_MONEY
        sessions_in_market = 0

        for bar in prices.index:
            bar_prices = prices.loc[bar]
            if bar in orders.order_bars:
                for symbol in symbols:
                    price = float(cast(float, bar_prices[symbol]))
                    delta = orders.delta_for(
                        BarOrderContext(
                            bar=bar,
                            symbol=symbol,
                            close=price,
                            equity=self._equity(cash, holdings, bar_prices),
                            cash=cash,
                            held_shares=holdings[symbol],
                        )
                    )
                    if delta == NO_DELTA:
                        continue
                    cash, charged = self._apply_trade(
                        bar, symbol, delta, price, cash, holdings, trade_rows
                    )
                    total_cost += charged
                    traded_notional += abs(notional(delta, price))
            equity = self._equity(cash, holdings, bar_prices)
            equity_total += equity
            if any(shares != FLAT_POSITION for shares in holdings.values()):
                sessions_in_market += 1
            values.append(float(equity))
            cash_history.append(float(cash))
            holdings_history.append(dict(holdings))

        trade_log = pd.DataFrame(trade_rows, columns=list(TRADE_LOG_COLUMNS))
        return SimulationResult(
            portfolio_value=pd.Series(
                values, index=prices.index, dtype=float, name=PORTFOLIO_VALUE_SERIES_NAME
            ),
            cash=pd.Series(cash_history, index=prices.index, dtype=float, name=CASH_SERIES_NAME),
            holdings=pd.DataFrame(holdings_history, index=prices.index, columns=list(symbols)),
            trade_log=trade_log,
            total_cost=total_cost,
            trade_count=len(trade_rows),
            activity=self._activity(
                trade_log, sessions_in_market, len(prices.index), traded_notional, equity_total
            ),
        )

    def _activity(
        self,
        trade_log: pd.DataFrame,
        sessions_in_market: int,
        total_sessions: int,
        traded_notional: Decimal,
        equity_total: Decimal,
    ) -> SimulationActivity:
        """Paired here rather than reconstructed later: this is the one place
        that saw every fill in order, with the position state that produced
        it."""
        return SimulationActivity(
            sessions_in_market=sessions_in_market,
            total_sessions=total_sessions,
            traded_notional=traded_notional,
            average_equity=(
                equity_total / Decimal(total_sessions) if total_sessions else ZERO_MONEY
            ),
            round_trips=self._round_trip_pairer.pair(trade_log),
        )

    def _apply_trade(
        self,
        bar: Hashable,
        symbol: str,
        delta: int,
        price: float,
        cash: Decimal,
        holdings: dict[str, int],
        trade_rows: list[dict[str, Any]],
    ) -> tuple[Decimal, Decimal]:
        side: TradeSide = TRADE_SIDE_BUY if delta > NO_DELTA else TRADE_SIDE_SELL
        cost = self._cost_model.charge(side, abs(delta), price)
        position_after = holdings[symbol] + delta
        if not self._allow_short and position_after < FLAT_POSITION:
            raise ShortNotAllowedError(
                details={
                    "symbol": symbol,
                    "trade_date": str(bar),
                    "position_after": position_after,
                }
            )
        cash_after = cash_after_trade(cash, notional(delta, price), cost.total)
        if not self._allow_negative_cash and cash_after < ZERO_MONEY:
            raise InsufficientCashError(
                details={
                    "symbol": symbol,
                    "trade_date": str(bar),
                    "shortfall": str(-cash_after),
                }
            )
        holdings[symbol] = position_after
        trade_rows.append(
            {
                TRADE_LOG_COLUMN_TRADE_DATE: bar,
                TRADE_LOG_COLUMN_SYMBOL: symbol,
                TRADE_LOG_COLUMN_SIDE: side,
                TRADE_LOG_COLUMN_SHARES: abs(delta),
                TRADE_LOG_COLUMN_PRICE: price,
                TRADE_LOG_COLUMN_COST_TOTAL: cost.total,
                TRADE_LOG_COLUMN_CASH_AFTER: cash_after,
                TRADE_LOG_COLUMN_POSITION_AFTER: position_after,
            }
        )
        return cash_after, cost.total

    def _equity(self, cash: Decimal, holdings: dict[str, int], bar_prices: pd.Series) -> Decimal:
        """Cash plus the holdings marked at this bar. It is both the value the
        run reports and the capital a sizing rule commits a fraction of, so
        the two can never describe different accounts."""
        return cash + sum(
            (notional(shares, float(bar_prices[symbol])) for symbol, shares in holdings.items()),
            ZERO_MONEY,
        )

    def _require_priced_order_bars(self, orders: OrderSource, prices: pd.DataFrame) -> None:
        missing = orders.order_bars.difference(prices.index)
        if not missing.empty:
            raise TradePriceMissingError(
                details={"missing_dates": [str(value) for value in missing], "count": missing.size}
            )
