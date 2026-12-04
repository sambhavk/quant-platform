"""Every extension-point registry behind one generic endpoint.

The table below is the whole catalog surface: a path, where its members come
from, and which per-registry fields each entry carries in `extra`. Exposing a
new registry is one row here, which is what keeps the frontend free of entity
keys, labels, defaults and bounds.

No row names a member: the serializer reads a member's key, label and
`ParameterSpec` tuple, so a new implementation appears in its catalog with no
change to this module either.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Any, Final

from fastapi import APIRouter, Depends, Query

from app.constants.endpoints import (
    CATALOG_BENCHMARK_POLICIES,
    CATALOG_COST_MODELS,
    CATALOG_EXCHANGES,
    CATALOG_IMPACT_MODELS,
    CATALOG_INDICATOR_PREVIEW,
    CATALOG_INDICATORS,
    CATALOG_LABEL_BUILDERS,
    CATALOG_LEARNERS,
    CATALOG_METRICS,
    CATALOG_POSITION_SIZERS,
    CATALOG_RULE_OPERATORS,
    CATALOG_SEARCH_METHODS,
    CATALOG_STRATEGY_KINDS,
    CATALOG_TIMEFRAMES,
    CATALOG_VENDORS,
)
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.duplicate_preview_layer_error import DuplicatePreviewLayerError
from app.models.api.catalog_entry_response import CatalogEntryResponse
from app.models.api.indicator_config_record import IndicatorConfigRecord
from app.models.api.indicator_frame_response import IndicatorFrameResponse
from app.models.api.indicator_preview_request import IndicatorPreviewRequest
from app.models.api.page import Page
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.repositories.indicator_config_repository import IndicatorConfigRepository
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
    slice_in_memory,
)
from app.routers.providers import (
    RegistryContainer,
    get_catalog_serializer,
    get_exchange,
    get_indicator_config_repository,
    get_indicator_service,
    get_registries,
)
from app.services.catalog_serializer import CatalogSerializer
from app.services.config_default_reader import read_scalar_defaults
from app.services.indicator_service import IndicatorService

router = APIRouter(tags=["catalog"])
ONE_LAYER_PER_INDICATOR: Final = 1

InjectedRegistries = Annotated[RegistryContainer, Depends(get_registries)]
InjectedExchange = Annotated[ExchangeAdapter, Depends(get_exchange)]
InjectedSerializer = Annotated[CatalogSerializer, Depends(get_catalog_serializer)]
InjectedIndicators = Annotated[IndicatorService, Depends(get_indicator_service)]
InjectedIndicatorConfigs = Annotated[
    IndicatorConfigRepository, Depends(get_indicator_config_repository)
]
ExchangeQuery = Annotated[str | None, Query(min_length=1, alias="exchange")]

MemberSource = Callable[[RegistryContainer, str | None], Sequence[Any]]
# The registries are passed as well as the member, because a member does not
# know the registry that holds it: a row that has to answer "what else is
# registered beside this one" - the methods a learner family offers - cannot be
# written without them.
ExtraFields = Callable[[Any, ExchangeAdapter, RegistryContainer], dict[str, Any]]

NO_EXTRA_FIELDS: ExtraFields = lambda _member, _exchange, _registries: {}  # noqa: E731
VALUE_FIELD: Final = "value"


@dataclass(frozen=True, slots=True)
class CatalogRoute:
    path: str
    name: str
    members: MemberSource
    extra_fields: ExtraFields = field(default=NO_EXTRA_FIELDS)


def _searched_hyperparameter_names(member: Any) -> list[str]:
    """Every name the method's own candidates carry, checked against the
    family's declared ParameterSpec tuple."""
    names: list[str] = []
    for candidate in member.enumerate_candidates():
        names.extend(name for name in candidate if name not in names)
    return names


def _candidate_count(member: Any) -> int:
    return sum(1 for _ in member.enumerate_candidates())


def _family_methods(member: Any, registries: RegistryContainer) -> list[dict[str, Any]]:
    """Every method this family offers, which is what the Search tab's Method
    list is.

    The entry itself stays keyed on the family and keeps describing that
    family's own method, because that is what one method per family means.
    The list beside it is what a caller may name in `search_key`,
    the family's default first, so a screen never has to know that the opt-out
    is called `none`.
    """
    return [
        {
            "search_key": method.search_key,
            "label": getattr(method, "label", method.search_key),
            "repeat_count": method.repeat_count,
            "candidate_count": _candidate_count(method),
            # The values the method varies by default, which is what the Search
            # tab offers as an editable grid. Published per method rather than
            # per family, because the opt-out varies nothing and the screen must
            # be able to tell the difference without naming either.
            "candidate_grid": method.candidate_grid.as_lists(),
        }
        for method in registries.searches.methods_for(member.learner_key)
    ]


CATALOG_ROUTES: Final[tuple[CatalogRoute, ...]] = (
    CatalogRoute(
        path=CATALOG_EXCHANGES,
        name="list_exchange_catalog",
        members=lambda registries, _exchange: registries.exchanges.all(),
        extra_fields=lambda member, _exchange, _registries: {
            "currency_code": member.currency_code,
            "timezone_name": member.timezone_name,
            "trading_days_per_year": member.trading_days_per_year,
            "benchmark_symbol": member.benchmark_symbol,
            "supported_timeframes": [str(frame) for frame in member.supported_timeframes],
            "default_cost_model_key": member.default_cost_model_key,
            "allows_delivery_short": member.allows_delivery_short,
        },
    ),
    CatalogRoute(
        path=CATALOG_TIMEFRAMES,
        name="list_timeframe_catalog",
        members=lambda _registries, _exchange: tuple(Timeframe),
        extra_fields=lambda member, exchange, _registries: {
            "bars_per_year": member.bars_per_year(exchange)
        },
    ),
    CatalogRoute(
        path=CATALOG_VENDORS,
        name="list_vendor_catalog",
        members=lambda registries, _exchange: registries.price_sources.all(),
        extra_fields=lambda member, _exchange, _registries: {
            "supported_timeframes": [str(frame) for frame in member.supported_timeframes]
        },
    ),
    CatalogRoute(
        path=CATALOG_INDICATORS,
        name="list_indicator_catalog",
        members=lambda registries, _exchange: registries.indicators.all(),
        extra_fields=lambda member, _exchange, _registries: {"output_name": member.output_name},
    ),
    CatalogRoute(
        path=CATALOG_LEARNERS,
        name="list_learner_catalog",
        members=lambda registries, _exchange: registries.learners.all(),
        extra_fields=lambda member, _exchange, _registries: {
            "requires_discretized_features": member.requires_discretized_features,
            "label_kind": member.label_kind,
        },
    ),
    CatalogRoute(
        path=CATALOG_LABEL_BUILDERS,
        name="list_label_builder_catalog",
        members=lambda registries, _exchange: registries.label_builders.all(),
        extra_fields=lambda member, _exchange, _registries: {"label_kind": member.label_kind},
    ),
    CatalogRoute(
        path=CATALOG_RULE_OPERATORS,
        name="list_rule_operator_catalog",
        members=lambda registries, _exchange: registries.operators.all(),
    ),
    CatalogRoute(
        path=CATALOG_COST_MODELS,
        name="list_cost_model_catalog",
        members=lambda registries, exchange: (
            registries.cost_models.for_exchange(exchange)
            if exchange
            else registries.cost_models.all()
        ),
        extra_fields=lambda member, _exchange, _registries: {
            "exchange_keys": list(member.exchange_keys)
        },
    ),
    CatalogRoute(
        path=CATALOG_IMPACT_MODELS,
        name="list_impact_model_catalog",
        members=lambda registries, _exchange: registries.impact_models.all(),
    ),
    CatalogRoute(
        path=CATALOG_POSITION_SIZERS,
        name="list_position_sizer_catalog",
        members=lambda registries, _exchange: registries.position_sizers.all(),
    ),
    CatalogRoute(
        path=CATALOG_BENCHMARK_POLICIES,
        name="list_benchmark_policy_catalog",
        members=lambda registries, _exchange: registries.benchmark_policies.all(),
    ),
    CatalogRoute(
        path=CATALOG_METRICS,
        name="list_metric_catalog",
        members=lambda registries, _exchange: registries.metrics.all(),
        extra_fields=lambda member, _exchange, _registries: {
            "higher_is_better": member.higher_is_better,
            # The definition and the reading of the number travel with the
            # metric, so the comparison table never hardcodes either.
            "description": member.description,
            "unit": member.unit,
        },
    ),
    CatalogRoute(
        path=CATALOG_STRATEGY_KINDS,
        name="list_strategy_kind_catalog",
        members=lambda registries, _exchange: registries.strategy_kinds.all(),
        extra_fields=lambda member, _exchange, _registries: {
            "requires_training": member.requires_training,
            # What the kind's own config model applies to a field left out, so a
            # builder screen starts from these rather than keeping a second copy
            # of them that can drift out of step.
            "config_defaults": read_scalar_defaults(member.config_model),
        },
    ),
    CatalogRoute(
        path=CATALOG_SEARCH_METHODS,
        name="list_search_method_catalog",
        members=lambda registries, _exchange: registries.searches.all(),
        extra_fields=lambda member, _exchange, registries: {
            "learner_key": member.learner_key,
            "search_key": member.search_key,
            "repeat_count": member.repeat_count,
            "searched_hyperparameters": _searched_hyperparameter_names(member),
            "candidate_count": _candidate_count(member),
            "candidate_grid": member.candidate_grid.as_lists(),
            "methods": _family_methods(member, registries),
        },
    ),
)


def _build_handler(route: CatalogRoute) -> Callable[..., Page[CatalogEntryResponse]]:
    def read_catalog(
        registries: InjectedRegistries,
        default_exchange: InjectedExchange,
        serializer: InjectedSerializer,
        limit: LimitQuery = DEFAULT_LIMIT,
        offset: OffsetQuery = DEFAULT_OFFSET,
        exchange: ExchangeQuery = None,
    ) -> Page[CatalogEntryResponse]:
        members = route.members(registries, exchange)
        page, total = slice_in_memory(members, limit, offset)
        entries = [
            serializer.serialize(member, route.extra_fields(member, default_exchange, registries))
            for member in page
        ]
        return paginate(entries, total, limit, offset)

    read_catalog.__name__ = route.name
    return read_catalog


for catalog_route in CATALOG_ROUTES:
    router.get(
        catalog_route.path,
        response_model=Page[CatalogEntryResponse],
        name=catalog_route.name,
    )(_build_handler(catalog_route))


@router.post(CATALOG_INDICATOR_PREVIEW, response_model=IndicatorFrameResponse)
def preview_indicators(
    request: IndicatorPreviewRequest,
    indicators: InjectedIndicators,
    indicator_configs: InjectedIndicatorConfigs,
) -> IndicatorFrameResponse:
    """The preview draws the stored configurations the request names, which is
    what the ticker plot promises: every layer uses exactly the configuration
    saved in the registry, so a plot and a strategy built on the same version
    cannot disagree. An id that resolves to no row raises
    UnknownIndicatorConfigError naming it."""
    records = indicator_configs.get_many(tuple(request.indicator_config_ids))
    _reject_repeated_indicators(records)
    specs = tuple(
        ResolvedIndicatorSpec(
            indicator_key=record.indicator_key,
            column_name=record.indicator_key,
            resolved=dict(record.parameters),
        )
        for record in records
    )
    frame = indicators.build_indicator_frame(
        request.symbol, request.start_date, request.end_date, specs
    )
    return IndicatorFrameResponse.from_frame(frame)


def _reject_repeated_indicators(records: tuple[IndicatorConfigRecord, ...]) -> None:
    """A layer's column is named after its indicator, so two configurations of
    one indicator in the same preview would collapse into a single column and
    silently drop a layer."""
    keys = [record.indicator_key for record in records]
    repeated = sorted({key for key in keys if keys.count(key) > ONE_LAYER_PER_INDICATOR})
    if repeated:
        raise DuplicatePreviewLayerError(details={"indicator_keys": repeated})
