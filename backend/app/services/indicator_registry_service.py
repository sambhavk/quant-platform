"""The stored indicator registry the indicator screens read (S-25.2 G-1).

It joins two sources that neither one can answer alone: IndicatorRegistry
knows what an indicator computes, its parameter bounds and how much warmup a
value costs, while IndicatorConfigRepository knows which parameters are in
force, which version they are, and who is pinned to an older one.

Seeding is lazy and idempotent. The alternative - a migration inserting one
row per shipped indicator - would make adding an indicator a code change plus
a migration, and S-24.4 promises it is one function, one definition and one
test. So the first read of the registry materialises the configurations that
are missing, from each definition's own defaults, and every read after that
finds them already there.
"""

from __future__ import annotations

from app.constants.indicators import FIRST_INDICATOR_CONFIG_VERSION
from app.domain.indicators.indicator_definition import IndicatorDefinition
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.domain.indicators.parameter_spec import ParameterValue
from app.exceptions.indicator_config_mismatch_error import IndicatorConfigMismatchError
from app.models.api.indicator_config_create_request import IndicatorConfigCreateRequest
from app.models.api.indicator_config_record import IndicatorConfigRecord
from app.models.api.indicator_config_response import IndicatorConfigResponse
from app.models.api.indicator_detail_response import IndicatorDetailResponse
from app.models.api.indicator_parameter_response import IndicatorParameterResponse
from app.models.api.indicator_registry_entry_response import IndicatorRegistryEntryResponse
from app.models.api.indicator_usage_response import IndicatorUsageResponse
from app.repositories.indicator_config_repository import IndicatorConfigRepository
from app.services.parameter_resolver import ParameterResolver

NO_PINS = 0
NO_ACTIVE_CONFIG_ID = 0


class IndicatorRegistryService:
    def __init__(
        self,
        registry: IndicatorRegistry,
        configs: IndicatorConfigRepository,
        resolver: ParameterResolver,
    ) -> None:
        self._registry = registry
        self._configs = configs
        self._resolver = resolver

    def list_registry(self) -> tuple[IndicatorRegistryEntryResponse, ...]:
        """Four queries whatever the registry's size once every indicator is
        seeded: the active rows, the pin counts by indicator, the pin counts by
        configuration and the version counts. The seed step hands back the
        active rows it read, so this does not ask for them twice. The list is
        the platform's busiest indicator read, so it never asks per row."""
        active_by_key = self._seed_missing_configurations()
        pinned_by_indicator = self._configs.pinned_counts_by_indicator()
        pinned_by_config = self._configs.pinned_counts()
        version_counts = self._configs.version_counts()
        return tuple(
            IndicatorRegistryEntryResponse.from_definition(
                definition=definition,
                active_config=IndicatorConfigResponse.from_record(
                    active_by_key[definition.key],
                    pinned_by_config.get(active_by_key[definition.key].id, NO_PINS),
                ),
                version_count=version_counts.get(definition.key, NO_PINS),
                pinned_by_count=pinned_by_indicator.get(definition.key, NO_PINS),
            )
            for definition in self._registry.all()
        )

    def read_indicator(self, indicator_key: str) -> IndicatorDetailResponse:
        definition = self._registry.get(indicator_key)
        active = self._active_configuration(definition)
        pinned_by_config = self._configs.pinned_counts(indicator_key)
        return IndicatorDetailResponse(
            **IndicatorRegistryEntryResponse.from_definition(
                definition=definition,
                active_config=IndicatorConfigResponse.from_record(
                    active, pinned_by_config.get(active.id, NO_PINS)
                ),
                version_count=len(self._configs.list_for_indicator(indicator_key)),
                pinned_by_count=sum(pinned_by_config.values()),
            ).model_dump(),
            parameters=[
                IndicatorParameterResponse.from_spec(
                    spec, active.parameters.get(spec.name, spec.default)
                )
                for spec in definition.parameters
            ],
        )

    def list_versions(self, indicator_key: str) -> tuple[IndicatorConfigResponse, ...]:
        self._active_configuration(self._registry.get(indicator_key))
        pinned_by_config = self._configs.pinned_counts(indicator_key)
        return tuple(
            IndicatorConfigResponse.from_record(record, pinned_by_config.get(record.id, NO_PINS))
            for record in self._configs.list_for_indicator(indicator_key)
        )

    def create_version(
        self, indicator_key: str, request: IndicatorConfigCreateRequest
    ) -> IndicatorConfigResponse:
        definition = self._registry.get(indicator_key)
        previous = self._active_configuration(definition)
        parameters = self._resolve_parameters(definition, request)
        record = self._configs.insert_active(
            IndicatorConfigRecord(
                indicator_key=indicator_key,
                version_number=FIRST_INDICATOR_CONFIG_VERSION,
                parameters=parameters,
                plot_axis=request.plot_axis or previous.plot_axis,
                warmup_bars=definition.warmup_bars(parameters),
                is_active=True,
                reading_note=(
                    request.reading_note
                    if request.reading_note is not None
                    else previous.reading_note
                ),
                caveat_note=(
                    request.caveat_note if request.caveat_note is not None else previous.caveat_note
                ),
            )
        )
        return IndicatorConfigResponse.from_record(record, NO_PINS)

    def delete_version(self, indicator_key: str, version_number: int) -> None:
        self._registry.get(indicator_key)
        self._configs.delete(indicator_key, version_number)

    def list_usages(self, indicator_key: str) -> tuple[IndicatorUsageResponse, ...]:
        definition = self._registry.get(indicator_key)
        active = self._active_configuration(definition)
        return tuple(
            IndicatorUsageResponse.from_usage(usage, active.id)
            for usage in self._configs.list_usages(indicator_key)
        )

    def pinned_configuration(
        self, indicator_key: str, indicator_config_id: int | None
    ) -> IndicatorConfigRecord:
        """What a strategy version pins for one indicator entry: the
        configuration the body named, or the active one when it named none
        (decision D-B). Seeding lives here and not in the version assembler,
        because this service is what guarantees every registered indicator has
        an active configuration to adopt."""
        definition = self._registry.get(indicator_key)
        if indicator_config_id is None:
            return self._active_configuration(definition)
        named = self._configs.get(indicator_config_id)
        if named.indicator_key != definition.key:
            raise IndicatorConfigMismatchError(
                details={
                    "indicator_key": definition.key,
                    "indicator_config_id": indicator_config_id,
                    "configured_indicator_key": named.indicator_key,
                }
            )
        return named

    def active_configuration_ids(self) -> dict[str, int]:
        """Every indicator's active configuration id, which is what a new
        strategy version pins to (decision D-B: auto-adopt). Seeds the
        indicators that have none, because a version cannot pin a
        configuration that does not exist yet."""
        return {key: record.id for key, record in self._seed_missing_configurations().items()}

    def stored_active_configuration_ids(self) -> set[int]:
        """The active configuration ids as stored, seeding nothing. For a
        reader rather than a writer: `GET /api/strategies` compares a
        version's pins against these, and a GET that seeded rows would write
        on a path the caller only read (S-25.2 G-3). An indicator with no
        active configuration simply has no id here, which makes any pin to it
        behind - which it is."""
        return {record.id for record in self._configs.list_active()}

    def _active_configuration(self, definition: IndicatorDefinition) -> IndicatorConfigRecord:
        existing = self._configs.get_active(definition.key)
        return existing if existing is not None else self._seed(definition)

    def _seed_missing_configurations(self) -> dict[str, IndicatorConfigRecord]:
        """The active configuration of every registered indicator, seeding the
        ones that have none. Returned rather than discarded so a caller that
        needs the active map does not read it a second time."""
        active_by_key = {record.indicator_key: record for record in self._configs.list_active()}
        for definition in self._registry.all():
            if definition.key not in active_by_key:
                active_by_key[definition.key] = self._seed(definition)
        return active_by_key

    def _seed(self, definition: IndicatorDefinition) -> IndicatorConfigRecord:
        parameters: dict[str, ParameterValue] = {
            spec.name: spec.default for spec in definition.parameters
        }
        return self._configs.insert_active(
            IndicatorConfigRecord(
                indicator_key=definition.key,
                version_number=FIRST_INDICATOR_CONFIG_VERSION,
                parameters=dict(parameters),
                plot_axis=definition.default_plot_axis,
                warmup_bars=definition.warmup_bars(parameters),
                is_active=True,
                reading_note=definition.default_reading_note or None,
                caveat_note=definition.default_caveat_note or None,
            )
        )

    def _resolve_parameters(
        self, definition: IndicatorDefinition, request: IndicatorConfigCreateRequest
    ) -> dict[str, ParameterValue]:
        resolved = self._resolver.resolve(definition.key, request.parameter_choices)
        return {name: parameter.value for name, parameter in resolved.items()}
