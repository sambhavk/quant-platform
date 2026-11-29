"""The vectorized core: a trade frame in, a daily value series out (S-6.13).

Adapted from the ML4T p8 marketsimcode.compute_portvals walk (S-25.4). The
per-bar cash and holdings loop and the valuation line are the course's; the
CostModel seam, Decimal money, the cash and short guards and the structured
trade log are the additions.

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
from app.domain.simulation.cost_model import CostModel, TradeSide
from app.domain.simulation.money import to_money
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
    ) -> None:
        self._cost_model = cost_model
        self._allow_short = allow_short
        self._allow_negative_cash = allow_negative_cash

    def simulate(
        self, trades: pd.DataFrame, prices: pd.DataFrame, starting_capital: Decimal
    ) -> SimulationResult:
        symbols = tuple(trades.columns)
        self._require_priced_trade_dates(trades, prices)
        cash = starting_capital
        holdings = dict.fromkeys(symbols, FLAT_POSITION)
        total_cost = ZERO_MONEY
        trade_rows: list[dict[str, Any]] = []
        values: list[float] = []
        cash_history: list[float] = []
        holdings_history: list[dict[str, int]] = []

        for bar in prices.index:
            if bar in trades.index:
                for symbol in symbols:
                    delta = int(cast(int, trades.at[bar, symbol]))
                    if delta == NO_DELTA:
                        continue
                    price = float(cast(float, prices.at[bar, symbol]))
                    cash, charged = self._apply_trade(
                        bar, symbol, delta, price, cash, holdings, trade_rows
                    )
                    total_cost += charged
            values.append(float(cash) + self._holdings_value(holdings, prices.loc[bar]))
            cash_history.append(float(cash))
            holdings_history.append(dict(holdings))

        return SimulationResult(
            portfolio_value=pd.Series(
                values, index=prices.index, dtype=float, name=PORTFOLIO_VALUE_SERIES_NAME
            ),
            cash=pd.Series(cash_history, index=prices.index, dtype=float, name=CASH_SERIES_NAME),
            holdings=pd.DataFrame(holdings_history, index=prices.index, columns=list(symbols)),
            trade_log=pd.DataFrame(trade_rows, columns=list(TRADE_LOG_COLUMNS)),
            total_cost=total_cost,
            trade_count=len(trade_rows),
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
        cash_after = cash - Decimal(delta) * to_money(price) - cost.total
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

    def _holdings_value(self, holdings: dict[str, int], bar_prices: pd.Series) -> float:
        return float(sum(shares * float(bar_prices[symbol]) for symbol, shares in holdings.items()))

    def _require_priced_trade_dates(self, trades: pd.DataFrame, prices: pd.DataFrame) -> None:
        traded = trades.index[(trades != NO_DELTA).any(axis=1)]
        missing = traded.difference(prices.index)
        if not missing.empty:
            raise TradePriceMissingError(
                details={"missing_dates": [str(value) for value in missing], "count": missing.size}
            )
