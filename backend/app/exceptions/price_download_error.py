"""The price vendor failed or returned an unusable row."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PRICE_DOWNLOAD_FAILED
from app.exceptions.domain_error import DomainError


class PriceDownloadError(DomainError):
    code: ClassVar[str] = ERR_PRICE_DOWNLOAD_FAILED
