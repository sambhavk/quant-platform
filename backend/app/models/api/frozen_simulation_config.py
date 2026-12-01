"""What a run was frozen with, beyond the keys it already records (S-25.2 G-7).

A typed document rather than a free dict: it is stored as one jsonb column and
read back a year later by a screen that prints every field, so the shape has
to be the same going in and coming out. One column because none of these is
ever filtered, sorted or joined on - they are displayed, and only together.

`trained_model_sha256` is the digest of the artifact the run actually loaded,
not a pointer to the current one: that is the difference between a run that
can be explained and a run that can only be re-run.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class FrozenSimulationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    round_lot: int
    execution_delay_sessions: int
    impact_model_key: str
    impact_model_parameters: dict[str, Decimal]
    benchmark_symbol: str
    indicator_config_ids: list[int]
    trained_model_sha256: str | None = None
