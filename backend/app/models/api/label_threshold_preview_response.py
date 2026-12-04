"""What GET /api/strategies/{id}/versions/{id}/label-preview returns.

The Labels tab prints quantiles, which say nothing about the returns they
select: a 0.67/0.33 pair over an upside-heavy training year can mean a +3.67%
bar for going long against a -1.67% bar for going short. This answers what the
quantiles resolve to in return terms, and whether the cost floor rather than
the data set each bar.

Nothing here is fitted, queued or stored: it is a read of the version's own
training window. is_available is false, with null thresholds, when that window
is not stored yet - mirroring the fetch plan's is_fetch_required rather than
erroring or fetching, because opening a tab must not pull bars.

Plain floats rather than Decimal, matching TrainedModelResponse's thresholds.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class LabelThresholdPreviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_available: bool
    buy_threshold: float | None
    sell_threshold: float | None
    buy_quantile_value: float | None
    sell_quantile_value: float | None
    is_buy_cost_floored: bool
    is_sell_cost_floored: bool
    cost_floor: float
    rows_used: int
    training_start: date | None
    training_end: date | None
