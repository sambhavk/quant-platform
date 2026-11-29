"""Label-builder keys and label values (S-6.7). Kept apart from
constants/learners.py because a labeling rule and a model family are separate
extension points (S-24.5, S-24.6)."""

from __future__ import annotations

from typing import Final

LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE: Final = "forward_return_quantile"
LABEL_BUILDER_KEY_DAILY_RETURN_REWARD: Final = "daily_return_reward"

LABEL_KIND_CLASS: Final = "class"
LABEL_KIND_REWARD: Final = "reward"

LABEL_LONG: Final = 1
LABEL_CASH: Final = 0
LABEL_SHORT: Final = -1
LABEL_CLASSES: Final[tuple[int, ...]] = (LABEL_SHORT, LABEL_CASH, LABEL_LONG)

REWARD_THRESHOLD: Final = 0.0
MINIMUM_BIN_COUNT: Final = 2
MAXIMUM_BIN_COUNT: Final = 50
MINIMUM_FORWARD_DAYS: Final = 1
MAXIMUM_FORWARD_DAYS: Final = 60
