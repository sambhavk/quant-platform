"""How many sessions one label reaches forward.

A forward-return label spans `forward_days` bars and is entered
`execution_delay_days` after the bar it was computed on, so the last label of
any period is a function of prices up to that many sessions later. That number
is what a purge gap has to cover, and it is a property of the version's label
configuration rather than of the platform: a version that asks for a longer
forward return needs a longer purge, and nothing else about it changes.

The parameter is read by name because `forward_days` is what the forward-return
family calls it. A label builder that declares no such parameter reaches forward
by the shipped default, which is the conservative reading: assuming zero would
let a purge of zero through.

Two shapes carry that parameter and both arrive here, so the reading of it is
written once: a body being assembled into a version offers ParameterChoices,
while a stored version offers its resolved-parameter record. The record is the
better source where it exists - it holds the value the builder actually
defaulted to, which a body that declared no choice never names.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from app.constants.learners import DEFAULT_FORWARD_DAYS
from app.constants.simulation import EXECUTION_DELAY_DAYS
from app.constants.strategies import CONFIG_FIELD_LABEL, CONFIG_FIELD_LABEL_BUILDER_KEY
from app.models.api.parameter_choice import ParameterChoice
from app.models.api.resolved_parameter import ResolvedParameter

PARAMETER_NAME_FORWARD_DAYS: Final = "forward_days"


@dataclass(frozen=True, slots=True)
class LabelHorizon:
    forward_days: int
    execution_delay_days: int = EXECUTION_DELAY_DAYS

    @property
    def trading_days(self) -> int:
        """The clear sessions a period needs behind it before the next one may
        begin: the bars the label spans plus the delay before it is entered."""
        return self.forward_days + self.execution_delay_days

    @classmethod
    def shipped_default(cls) -> LabelHorizon:
        """What a caller with no version in hand has to assume - a split
        preview, or a window validated outside a version's own save."""
        return cls(forward_days=DEFAULT_FORWARD_DAYS)

    @classmethod
    def from_label_parameter_choices(
        cls, parameter_choices: Mapping[str, ParameterChoice]
    ) -> LabelHorizon:
        """What a body being assembled into a version offers."""
        chosen = parameter_choices.get(PARAMETER_NAME_FORWARD_DAYS)
        return cls._from_value(None if chosen is None else chosen.value)

    @classmethod
    def for_version(
        cls, config: Mapping[str, Any], resolved_parameters: Mapping[str, Any]
    ) -> LabelHorizon:
        """What a stored version offers: the resolved value recorded under the
        label builder its config names. A version whose kind labels nothing -
        a manual rule set - has neither, and reaches forward not at all; the
        shipped default is still what it is held to, because this is not the
        place that decides whether a version labels."""
        builder_key = cls._label_builder_key(config)
        if builder_key is None:
            return cls.shipped_default()
        owner = resolved_parameters.get(builder_key)
        if not isinstance(owner, Mapping):
            return cls.shipped_default()
        entry = owner.get(PARAMETER_NAME_FORWARD_DAYS)
        if entry is None:
            return cls.shipped_default()
        return cls._from_value(ResolvedParameter.model_validate(entry).value)

    @staticmethod
    def _label_builder_key(config: Mapping[str, Any]) -> str | None:
        label = config.get(CONFIG_FIELD_LABEL)
        if not isinstance(label, Mapping):
            return None
        key = label.get(CONFIG_FIELD_LABEL_BUILDER_KEY)
        return key if isinstance(key, str) else None

    @classmethod
    def _from_value(cls, value: int | float | str | None) -> LabelHorizon:
        """A fractional value is rounded up, never down: the purge may be
        longer than the label needs, and must never be shorter. A value that
        is not a number at all is no answer, so the shipped default stands."""
        if value is None or isinstance(value, str):
            return cls.shipped_default()
        return cls(forward_days=math.ceil(value))
