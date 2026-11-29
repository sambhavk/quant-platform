"""Target positions in, signed share deltas out, with the execution delay
that makes a backtest honest (S-6.11, AC-leak-1).

The delay is applied here and nowhere else: a strategy decides on a bar's
close and the order fills on the next bar, so a signal can never pay itself.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd

from app.constants.simulation import EXECUTION_DELAY_DAYS
from app.domain.simulation.position_sizer import PositionSizer
from app.exceptions.non_integral_trade_error import NonIntegralTradeError
from app.exceptions.zero_position_size_error import ZeroPositionSizeError

FLAT_POSITION = 0
NO_SHARES = 0


class TradeBuilder:
    def __init__(
        self, sizer: PositionSizer, execution_delay_days: int = EXECUTION_DELAY_DAYS
    ) -> None:
        self._sizer = sizer
        self._execution_delay_days = execution_delay_days

    def build(
        self,
        symbol: str,
        target_positions: pd.Series,
        prices: pd.Series,
        starting_capital: Decimal,
    ) -> pd.DataFrame:
        """One column named symbol, indexed like target_positions, holding the
        integer signed share delta to execute on each bar."""
        executed = target_positions.shift(self._execution_delay_days).fillna(FLAT_POSITION)
        sizing_price = float(prices.iloc[0])
        target_shares = pd.Series(
            [
                self._shares_for(symbol, int(position), sizing_price, starting_capital)
                for position in executed
            ],
            index=target_positions.index,
            dtype=float,
        )
        deltas = target_shares.diff().fillna(target_shares.iloc[0])
        self._require_integral(symbol, deltas)
        return deltas.astype(int).to_frame(name=symbol)

    def _shares_for(
        self, symbol: str, position: int, price: float, starting_capital: Decimal
    ) -> int:
        shares = self._sizer.shares_for_position(position, price, starting_capital)
        if position != FLAT_POSITION and shares == NO_SHARES:
            raise ZeroPositionSizeError(
                details={
                    "symbol": symbol,
                    "position": position,
                    "price": price,
                    "position_sizer_key": self._sizer.key,
                }
            )
        return shares

    def _require_integral(self, symbol: str, deltas: pd.Series) -> None:
        fractional = deltas[deltas != deltas.round()]
        if not fractional.empty:
            raise NonIntegralTradeError(
                details={
                    "symbol": symbol,
                    "bar_count": int(fractional.size),
                    "first_delta": float(fractional.iloc[0]),
                }
            )
