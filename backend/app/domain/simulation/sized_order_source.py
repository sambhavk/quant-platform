"""Size each order at the bar it is placed on, against the equity the account
holds at that moment.

Sizing from the first bar of the window froze one share count for the whole
run: every later order was quoted at a price that no longer existed, so it
either under-committed the account or overdrew it, and a capital fraction near
one then had to be padded down purely to keep the simulator's no-leverage
guard quiet. Here the target share count is computed when the order is placed,
from the live equity and that bar's close, which is also what makes the
strategy compound: a later entry, taken after the account has grown, is
proportionally larger than an earlier one.

An order is placed only where the executed target position changes. A position
already held keeps its share count until the signal itself moves, because
re-sizing it on every bar would trim and top up a holding nobody asked to
trade: at roughly thirty-three basis points for a round trip under the statutory
schedule, that churn costs more than the exposure it corrects.

What is sized is the target position, never the delta, so a flip from short to
long is affordable by construction too. The target is then clamped down in
whole round lots until the fill leaves the cash ledger non-negative after the
cost model's charge, which leaves the simulator's guard the genuine safety net
it was meant to be rather than the thing a run has to be tuned against.
"""

from __future__ import annotations

from decimal import Decimal
from typing import cast

import pandas as pd

from app.constants.simulation import TRADE_SIDE_BUY, TRADE_SIDE_SELL
from app.domain.simulation.bar_order_context import BarOrderContext
from app.domain.simulation.cash_ledger import cash_after_trade
from app.domain.simulation.cost_model import CostModel, TradeSide
from app.domain.simulation.money import notional
from app.domain.simulation.order_source import OrderSource
from app.domain.simulation.position_sizer import PositionSizer
from app.exceptions.non_integral_trade_error import NonIntegralTradeError
from app.exceptions.zero_position_size_error import ZeroPositionSizeError

FLAT_POSITION = 0
NO_SHARES = 0
NO_DELTA = 0
NO_LOTS = 0
ONE_LOT = 1
ONE_BAR = 1
LONG_SIGN = 1
SHORT_SIGN = -1
ZERO_MONEY = Decimal(0)


class SizedOrderSource(OrderSource):
    def __init__(
        self,
        executed_positions: pd.DataFrame,
        sizer: PositionSizer,
        cost_model: CostModel,
        allow_negative_cash: bool,
    ) -> None:
        self._executed_positions = executed_positions
        self._sizer = sizer
        self._cost_model = cost_model
        self._allow_negative_cash = allow_negative_cash
        self._order_bars = self._bars_where_the_target_changes(executed_positions)

    @property
    def symbols(self) -> tuple[str, ...]:
        return tuple(str(column) for column in self._executed_positions.columns)

    @property
    def order_bars(self) -> pd.Index:
        """Only the bars where the executed target position changes, which is
        where an order exists to size. In between, the account holds what it
        bought at the count it bought it at."""
        return self._order_bars

    def _bars_where_the_target_changes(self, executed_positions: pd.DataFrame) -> pd.Index:
        """The window opens flat, so the first bar is an order bar only if the
        strategy is already in the market on it - which the execution delay
        makes impossible for a delay of a bar or more."""
        previous = executed_positions.shift(ONE_BAR).fillna(FLAT_POSITION)
        return executed_positions.index[executed_positions.ne(previous).any(axis=1)]

    def delta_for(self, context: BarOrderContext) -> int:
        target = self._target_shares(context)
        delta = target - context.held_shares
        if delta == NO_DELTA or self._allow_negative_cash:
            return delta
        if self._is_affordable(context, delta):
            return delta
        return self._largest_affordable_delta(context, target)

    def _target_shares(self, context: BarOrderContext) -> int:
        position = int(cast(int, self._executed_positions.at[context.bar, context.symbol]))
        shares = self._sizer.shares_for_position(position, context.close, context.equity)
        self._require_integral(context, shares)
        if position != FLAT_POSITION and shares == NO_SHARES:
            raise ZeroPositionSizeError(
                details={
                    "symbol": context.symbol,
                    "trade_date": str(context.bar),
                    "position": position,
                    "price": context.close,
                    "position_sizer_key": self._sizer.key,
                }
            )
        return int(shares)

    def _require_integral(self, context: BarOrderContext, shares: int) -> None:
        """A sizer declares an int and the shipped members return one, but a
        sizer is a published extension point: a fractional count would reach
        the holdings as a float and quietly stop being a share count."""
        if shares != int(shares):
            raise NonIntegralTradeError(
                details={
                    "symbol": context.symbol,
                    "trade_date": str(context.bar),
                    "target_shares": float(shares),
                }
            )

    def _largest_affordable_delta(self, context: BarOrderContext, target: int) -> int:
        """The biggest whole-lot target, of the sign the strategy asked for,
        that the ledger can still pay for. Spending more cash can only leave
        less of it, so the search bisects the lot count; whatever it settles
        on has been checked, and a target of zero that is still unaffordable
        is left alone for the simulator's guard to refuse."""
        lot_size = self._sizer.round_lot
        sign = LONG_SIGN if target > NO_SHARES else SHORT_SIGN
        lowest, highest = NO_LOTS, abs(target) // lot_size
        while lowest < highest:
            candidate = (lowest + highest + ONE_LOT) // 2
            if self._is_affordable(context, self._delta_for_lots(context, sign, candidate)):
                lowest = candidate
            else:
                highest = candidate - ONE_LOT
        return self._delta_for_lots(context, sign, lowest)

    def _delta_for_lots(self, context: BarOrderContext, sign: int, lots: int) -> int:
        return sign * lots * self._sizer.round_lot - context.held_shares

    def _is_affordable(self, context: BarOrderContext, delta: int) -> bool:
        if delta == NO_DELTA:
            return True
        side: TradeSide = TRADE_SIDE_BUY if delta > NO_DELTA else TRADE_SIDE_SELL
        cost = self._cost_model.charge(side, abs(delta), context.close)
        cash_after = cash_after_trade(context.cash, notional(delta, context.close), cost.total)
        return cash_after >= ZERO_MONEY
