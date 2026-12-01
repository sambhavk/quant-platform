"""One indicator in full, as the detail screen's Overview and Parameters tabs
read it (S-25.2 G-1)."""

from __future__ import annotations

from app.constants.indicators import PLOT_AXES
from app.models.api.indicator_parameter_response import IndicatorParameterResponse
from app.models.api.indicator_registry_entry_response import IndicatorRegistryEntryResponse


class IndicatorDetailResponse(IndicatorRegistryEntryResponse):
    parameters: list[IndicatorParameterResponse] = []
    allowed_plot_axes: list[str] = list(PLOT_AXES)
