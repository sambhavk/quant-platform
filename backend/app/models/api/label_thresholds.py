"""The buy and sell thresholds a training run recorded (S-6.10).

A regression learner predicts a forward return, not a label, so turning its
prediction into a position needs the same two thresholds the labels were cut
at. They are stored on the trained model row and handed back here, rather than
recomputed, so a prediction is mapped exactly as training intended.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LabelThresholds:
    buy_threshold: float
    sell_threshold: float
