"""The price vendor returned no rows for a range with trading days."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PRICE_RESPONSE_EMPTY
from app.exceptions.domain_error import DomainError


class EmptyPriceResponseError(DomainError):
    code: ClassVar[str] = ERR_PRICE_RESPONSE_EMPTY
