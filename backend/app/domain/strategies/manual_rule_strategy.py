"""The rule-driven strategy (S-6.9).

The position state machine generalizes the user's own p8
ManualStrategy._decide_next_position: the eight hardcoded booleans become the
three rule trees, and the transitions are unchanged. When both entry rules
fire on one bar the position stays where it is, because a bar that is both a
buy and a sell signal is not a decision.
"""

from __future__ import annotations

import pandas as pd

from app.constants.strategies import POSITION_CASH, POSITION_LONG, POSITION_SHORT
from app.domain.strategies.rule_evaluator import RuleEvaluator
from app.exceptions.short_not_allowed_error import ShortNotAllowedError
from app.models.api.manual_rule_config import ManualRuleConfig
from app.models.api.rule_node import BooleanNode, Condition

NO_RULE_FIRES = False


class ManualRuleStrategy:
    def __init__(self, config: ManualRuleConfig, evaluator: RuleEvaluator) -> None:
        if config.short_entry is not None and not config.allow_short:
            raise ShortNotAllowedError(details={"reason": "short_entry_without_allow_short"})
        self._config = config
        self._evaluator = evaluator

    def target_positions(self, indicator_frame: pd.DataFrame, prices: pd.Series) -> pd.Series:
        del prices  # a rule strategy reads indicators, not prices
        long_entry = self._evaluator.evaluate(self._config.long_entry, indicator_frame)
        short_entry = self._evaluate_optional(self._config.short_entry, indicator_frame)
        exit_rule = self._evaluate_optional(self._config.exit_rule, indicator_frame)

        positions: list[int] = []
        current = POSITION_CASH
        for enters_long, enters_short, exits in zip(
            long_entry, short_entry, exit_rule, strict=True
        ):
            current = self._next_position(current, enters_long, enters_short, exits)
            positions.append(current)
        return pd.Series(positions, index=indicator_frame.index, dtype=int)

    def _evaluate_optional(
        self, node: Condition | BooleanNode | None, indicator_frame: pd.DataFrame
    ) -> pd.Series:
        """A rule the user did not write never fires, which is what makes
        short_entry and exit_rule optional without a branch per bar."""
        if node is None:
            return pd.Series(NO_RULE_FIRES, index=indicator_frame.index, dtype=bool)
        return self._evaluator.evaluate(node, indicator_frame)

    def _next_position(
        self, current: int, enters_long: bool, enters_short: bool, exits: bool
    ) -> int:
        if enters_long and enters_short:
            return current
        if current == POSITION_CASH:
            if enters_long:
                return POSITION_LONG
            if enters_short and self._config.allow_short:
                return POSITION_SHORT
            return POSITION_CASH
        if current == POSITION_LONG:
            return POSITION_CASH if exits or enters_short else POSITION_LONG
        return POSITION_CASH if exits or enters_long else POSITION_SHORT
