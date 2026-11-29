"""The one exception type every component raises (S-10.1).

The spec's error table (S-10.2) is the single source of both the message and
the response status, so the code is the only thing a raise site names. A raise
site passes http_status only for the one group the table gives two statuses
to: a registry key is 404 when it arrived as a path identifier and 422 when it
arrived in a body or a query string.
"""

from __future__ import annotations

from typing import Any

from app.constants.errors import (
    ERROR_HTTP_STATUS,
    ERROR_MESSAGES,
    HTTP_STATUS_INTERNAL,
)

UNKNOWN_CODE_MESSAGE = "An error occurred."


class DomainError(Exception):
    """A failure the design anticipates, carrying the code a client reacts to."""

    def __init__(
        self,
        error_code: str,
        *,
        http_status: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.error_code = error_code
        self.message = ERROR_MESSAGES.get(error_code, UNKNOWN_CODE_MESSAGE)
        self.http_status = http_status or ERROR_HTTP_STATUS.get(error_code, HTTP_STATUS_INTERNAL)
        self.details: dict[str, Any] = details or {}
        super().__init__(f"{error_code}: {self.message}")

    @property
    def is_client_error(self) -> bool:
        return 400 <= self.http_status < 500
