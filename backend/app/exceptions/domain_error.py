"""The one exception type every component raises.

The error table in app/constants/errors.py is the single source of both the
message and the response status, so the code is the only thing a raise site
names. A raise site passes http_status only for the one group that table gives
two statuses to: a registry key is 404 when it arrived as a path identifier and 422 when it
arrived in a body or a query string.
"""

from __future__ import annotations

from typing import Any, ClassVar

from app.constants.errors import (
    ERR_INTERNAL,
    ERROR_HTTP_STATUS,
    ERROR_MESSAGES,
    HTTP_STATUS_INTERNAL,
)

UNKNOWN_CODE_MESSAGE = "An error occurred."


class DomainError(Exception):
    """A failure the design anticipates, carrying the code a client reacts to.

    A named subclass binds its code as a class attribute and adds nothing
    else, so a raise site reads as the failure it describes while the message
    and the status still come from the one table.
    """

    code: ClassVar[str] = ERR_INTERNAL

    def __init__(
        self,
        error_code: str | None = None,
        *,
        http_status: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        error_code = error_code or type(self).code
        self.error_code = error_code
        self.message = ERROR_MESSAGES.get(error_code, UNKNOWN_CODE_MESSAGE)
        self.http_status = http_status or ERROR_HTTP_STATUS.get(error_code, HTTP_STATUS_INTERNAL)
        self.details: dict[str, Any] = details or {}
        super().__init__(f"{error_code}: {self.message}")

    @property
    def is_client_error(self) -> bool:
        return 400 <= self.http_status < 500
