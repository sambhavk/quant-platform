"""The stored configuration of a manual rule strategy (S-6.9)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.api.indicator_spec_config import IndicatorSpecConfig
from app.models.api.rule_node import RuleNode


class ManualRuleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    indicators: tuple[IndicatorSpecConfig, ...]
    long_entry: RuleNode
    short_entry: RuleNode | None = None
    exit_rule: RuleNode | None = None
    allow_short: bool = False
