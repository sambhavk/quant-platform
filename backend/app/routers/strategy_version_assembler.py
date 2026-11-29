"""Turn a strategy body into the version a repository can store (S-8.5).

This is request parsing, shared by POST /api/strategies and
POST /api/strategies/{id}/versions so the two cannot drift: the kind's own
registered config model validates the config document, the rule limits of
S-14 are applied at the model boundary, every declared parameter is resolved
through the one ParameterResolver, and an ML version's stored periods are
checked by the one WindowValidator.

Nothing here names a strategy kind, an indicator, a learner or a label
builder: each is read from the parsed config and resolved through its own
registry, which is what lets a third kind arrive with no change to this file
(R-18).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Final

from app.exceptions.short_not_allowed_error import ShortNotAllowedError
from app.exceptions.validation_period_required_error import ValidationPeriodRequiredError
from app.models.api.parameter_choice import ParameterChoice
from app.models.api.parameter_choice_set import ParameterChoiceSet
from app.models.api.period_set import PeriodSet
from app.models.api.rule_node import BooleanNode, Condition, assert_within_limits
from app.services.parameter_resolver import ParameterResolver
from app.services.window_validator import WindowValidator

INDICATORS_FIELD: Final = "indicators"
LEARNER_KEY_FIELD: Final = "learner_key"
LEARNER_CHOICES_FIELD: Final = "learner_parameter_choices"
LABEL_FIELD: Final = "label"
LABEL_KEY_FIELD: Final = "label_builder_key"
SHORT_ENTRY_FIELD: Final = "short_entry"
ALLOW_SHORT_FIELD: Final = "allow_short"
PARAMETER_CHOICES_FIELD: Final = "parameter_choices"
CONFIG_DUMP_MODE: Final = "json"


@dataclass(frozen=True, slots=True)
class VersionDraft:
    """What a validated body becomes: the config as it will be stored, one
    resolved value per declared parameter, and the short permission that the
    config and the request agreed on."""

    config: dict[str, Any]
    resolved_parameters: dict[str, Any]
    allow_short: bool


@dataclass(frozen=True, slots=True)
class VersionPeriods:
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None

    @property
    def are_complete(self) -> bool:
        return all(
            bound is not None
            for bound in (
                self.training_start,
                self.training_end,
                self.validation_start,
                self.validation_end,
            )
        )


class StrategyVersionAssembler:
    def __init__(
        self,
        config_model: type[Any],
        requires_training: bool,
        indicator_resolver: ParameterResolver,
        learner_resolver: ParameterResolver,
        label_resolver: ParameterResolver,
        window_validator: WindowValidator,
    ) -> None:
        self._config_model = config_model
        self._requires_training = requires_training
        self._indicator_resolver = indicator_resolver
        self._learner_resolver = learner_resolver
        self._label_resolver = label_resolver
        self._window_validator = window_validator

    def assemble(
        self,
        config: dict[str, Any],
        choices: ParameterChoiceSet,
        allow_short: bool,
        periods: VersionPeriods,
        exchange_key: str,
    ) -> VersionDraft:
        parsed = self._config_model.model_validate(config)
        self._assert_rules_within_limits(parsed)
        effective_short = allow_short or bool(getattr(parsed, ALLOW_SHORT_FIELD, False))
        self._assert_short_is_permitted(parsed, effective_short)
        self._assert_periods(periods, exchange_key)
        return VersionDraft(
            config=parsed.model_dump(mode=CONFIG_DUMP_MODE),
            resolved_parameters=self._resolve(parsed, choices),
            allow_short=effective_short,
        )

    # --- validation --------------------------------------------------------

    @staticmethod
    def _assert_rules_within_limits(parsed: Any) -> None:
        for name in type(parsed).model_fields:
            value = getattr(parsed, name)
            if isinstance(value, Condition | BooleanNode):
                assert_within_limits(value)

    @staticmethod
    def _assert_short_is_permitted(parsed: Any, allow_short: bool) -> None:
        if getattr(parsed, SHORT_ENTRY_FIELD, None) is not None and not allow_short:
            raise ShortNotAllowedError(details={"field": SHORT_ENTRY_FIELD})

    def _assert_periods(self, periods: VersionPeriods, exchange_key: str) -> None:
        """A version that will be trained needs both periods, because the
        search measures on the validation window and the fit refits on both
        (D-16). A manual version has neither and nothing to check."""
        if not self._requires_training:
            return
        if not periods.are_complete:
            raise ValidationPeriodRequiredError(
                details={
                    "training_start": str(periods.training_start),
                    "training_end": str(periods.training_end),
                    "validation_start": str(periods.validation_start),
                    "validation_end": str(periods.validation_end),
                }
            )
        self._window_validator.validate_version_periods(
            PeriodSet(
                training_start=periods.training_start,  # type: ignore[arg-type]
                training_end=periods.training_end,  # type: ignore[arg-type]
                validation_start=periods.validation_start,  # type: ignore[arg-type]
                validation_end=periods.validation_end,  # type: ignore[arg-type]
            ),
            exchange_key,
        )

    # --- resolution --------------------------------------------------------

    def _resolve(self, parsed: Any, choices: ParameterChoiceSet) -> dict[str, Any]:
        resolved: dict[str, Any] = {}
        for indicator in getattr(parsed, INDICATORS_FIELD, ()):
            owner_key = indicator.indicator_key
            resolved[owner_key] = self._owner_entry(
                self._indicator_resolver,
                owner_key,
                dict(indicator.parameter_choices),
                choices.indicators.get(owner_key, {}),
            )
        learner_key = getattr(parsed, LEARNER_KEY_FIELD, None)
        if isinstance(learner_key, str):
            resolved[learner_key] = self._owner_entry(
                self._learner_resolver,
                learner_key,
                dict(getattr(parsed, LEARNER_CHOICES_FIELD, {})),
                choices.learner,
            )
        label = getattr(parsed, LABEL_FIELD, None)
        if label is not None:
            label_key = getattr(label, LABEL_KEY_FIELD)
            resolved[label_key] = self._owner_entry(
                self._label_resolver,
                label_key,
                dict(getattr(label, PARAMETER_CHOICES_FIELD, {})),
                choices.label,
            )
        return resolved

    @staticmethod
    def _owner_entry(
        resolver: ParameterResolver,
        owner_key: str,
        config_choices: dict[str, ParameterChoice],
        request_choices: dict[str, ParameterChoice],
    ) -> dict[str, Any]:
        """The body's `parameter_choices` wins over a choice embedded in the
        config document, so the R-6 surface is the one a client edits."""
        merged = {**config_choices, **request_choices}
        return {
            name: parameter.model_dump()
            for name, parameter in resolver.resolve(owner_key, merged).items()
        }
