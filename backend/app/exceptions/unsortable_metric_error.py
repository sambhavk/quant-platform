"""A requested sort key names a metric with no promoted column."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNSORTABLE_METRIC
from app.exceptions.domain_error import DomainError


class UnsortableMetricError(DomainError):
    code: ClassVar[str] = ERR_UNSORTABLE_METRIC
