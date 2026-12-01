"""What POST /api/strategies accepts (S-8.5).

`config` is optional: a strategy created without one is a draft with no saved
version, which is what the Strategies table shows as `draft_only` and what the
Build screen holds before the first save (decision D-A). Everything else on
this model describes the strategy itself and is required either way.

`config` is an untyped document on purpose: the strategy kind's registered
definition owns its config model, so the router validates the document through
`StrategyKindRegistry.get(kind).config_model` and a third kind needs no change
to this model (S-24.11, R-18).
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.api.parameter_choice_set import ParameterChoiceSet

VERSION_FIELDS_NEED_A_CONFIG_MESSAGE = (
    "A strategy saved without a config saves no version, so seed, "
    "parameter_choices, allow_short and the period dates do not apply."
)
CONFIG_NEEDS_A_SEED_MESSAGE = "A version needs a seed, because a run has to replay exactly."
UNSEEDED = 0


class StrategyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    symbol_id: int
    config: dict[str, Any] | None = None
    seed: int | None = None
    description: str | None = Field(default=None, min_length=1)
    parameter_choices: ParameterChoiceSet = Field(default_factory=ParameterChoiceSet)
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None
    allow_short: bool = False

    @model_validator(mode="after")
    def reject_version_fields_without_a_config(self) -> StrategyCreateRequest:
        """A draft body carries the strategy and nothing else. Refusing the
        version fields rather than ignoring them is the difference between a
        caller learning that its periods were dropped and finding out later
        that the version it thought it saved does not exist."""
        if self.config is not None:
            if self.seed is None:
                raise ValueError(CONFIG_NEEDS_A_SEED_MESSAGE)
            return self
        version_fields = (
            self.seed,
            self.training_start,
            self.training_end,
            self.validation_start,
            self.validation_end,
        )
        if any(field is not None for field in version_fields) or self.allow_short:
            raise ValueError(VERSION_FIELDS_NEED_A_CONFIG_MESSAGE)
        if self.parameter_choices.learner or self.parameter_choices.label:
            raise ValueError(VERSION_FIELDS_NEED_A_CONFIG_MESSAGE)
        return self

    @property
    def version_seed(self) -> int:
        """The seed the first version records. Only read inside the branch
        that has a config, which the validator guarantees carries a seed, so
        the fallback is the floor the type needs and not a reachable value."""
        return self.seed if self.seed is not None else UNSEEDED
