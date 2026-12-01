"""Several runs on one axis (S-8.6, R-14, S-25.2 G-8).

A shape and nothing more: which axis the runs are laid on, whether each curve
is rebased to 100 and how a shorter run is carried forward are decisions
`RunComparisonBuilder` makes, because they are policy and this is a response.

Only one of `aligned_dates` and `aligned_ordinals` is populated, because the
two are different axes: filling both would let a chart plot a session ordinal
against a date and believe it.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.run_summary_response import RunSummaryResponse


class RunComparisonResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runs: list[RunSummaryResponse]
    align: str
    normalize: str
    aligned_dates: list[date] = []
    aligned_ordinals: list[int] = []
    series: dict[str, list[float | None]] = {}
    benchmark_series: dict[str, list[float | None]] = {}
