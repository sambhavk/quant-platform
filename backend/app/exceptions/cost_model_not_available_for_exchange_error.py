"""The requested cost model is not registered for the resolved exchange."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_COST_MODEL_NOT_FOR_EXCHANGE
from app.exceptions.domain_error import DomainError


class CostModelNotAvailableForExchangeError(DomainError):
    code: ClassVar[str] = ERR_COST_MODEL_NOT_FOR_EXCHANGE
