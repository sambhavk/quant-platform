"""Turn any registry member into a catalog entry (S-8.3, S-24.0).

One serializer for every registry of S-24: a member exposes an identifying
key, a human label and, where it has configurable inputs, a `ParameterSpec`
tuple, and that is all the catalog needs. The per-registry fields travel in
`extra`, so exposing a new registry is one row in the catalog router's table
rather than a new endpoint, a new response model and a new serializer (R-18,
AC-ext-4, AC-ext-5).

The attribute fallbacks exist because a registry keys its members on the field
that names them in its own domain - `key` for most, `vendor_key` for a price
source, `learner_key` for a search method - and the catalog must not care
which.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from app.domain.indicators.parameter_spec import ParameterSpec
from app.models.api.catalog_entry_response import CatalogEntryResponse, ParameterSpecResponse

KEY_ATTRIBUTES: Final[tuple[str, ...]] = ("key", "vendor_key", "learner_key")
LABEL_ATTRIBUTES: Final[tuple[str, ...]] = ("label", "search_key")
PARAMETERS_ATTRIBUTE: Final = "parameters"

NO_EXTRA: Final[Mapping[str, Any]] = {}


class CatalogSerializer:
    def serialize(
        self, member: object, extra: Mapping[str, Any] = NO_EXTRA
    ) -> CatalogEntryResponse:
        key = self._first_attribute(member, KEY_ATTRIBUTES) or str(member)
        return CatalogEntryResponse(
            key=key,
            label=self._first_attribute(member, LABEL_ATTRIBUTES) or key,
            parameters=[self._parameter(spec) for spec in self._parameters(member)],
            extra=dict(extra),
        )

    @staticmethod
    def _parameter(spec: ParameterSpec) -> ParameterSpecResponse:
        return ParameterSpecResponse(
            name=spec.name,
            label=spec.label,
            kind=spec.kind,
            default=spec.default,
            minimum=spec.minimum,
            maximum=spec.maximum,
            allowed_values=list(spec.allowed_values) if spec.allowed_values else None,
            warmup_contribution=spec.warmup_contribution,
        )

    @staticmethod
    def _parameters(member: object) -> Sequence[ParameterSpec]:
        declared = getattr(member, PARAMETERS_ATTRIBUTE, ())
        if not isinstance(declared, Sequence):
            return ()
        return tuple(spec for spec in declared if isinstance(spec, ParameterSpec))

    @staticmethod
    def _first_attribute(member: object, names: tuple[str, ...]) -> str | None:
        for name in names:
            value = getattr(member, name, None)
            if isinstance(value, str) and value:
                return value
        return None
