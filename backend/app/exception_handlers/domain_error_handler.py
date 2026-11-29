"""The only place an exception becomes an HTTP response (S-10.1). No other
try/except in the codebase converts an exception to a response."""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.config.logging_config import get_logger
from app.constants.errors import (
    ERR_INTERNAL,
    ERR_VALIDATION,
    ERROR_MESSAGES,
    HTTP_STATUS_INTERNAL,
    HTTP_STATUS_UNPROCESSABLE,
)
from app.exceptions.domain_error import DomainError

logger = get_logger(__name__)

REQUEST_ID_HEADER = "X-Request-Id"


def _error_body(error_code: str, message: str, details: dict[str, Any]) -> dict[str, Any]:
    return {"error_code": error_code, "message": message, "details": details}


async def handle_domain_error(request: Request, exc: Exception) -> JSONResponse:
    error = exc if isinstance(exc, DomainError) else DomainError(ERR_INTERNAL)
    log = logger.bind(
        error_code=error.error_code,
        path=request.url.path,
        request_id=request.headers.get(REQUEST_ID_HEADER),
    )
    if error.is_client_error:
        log.warning(error.error_code, details=error.details)
    else:
        log.error(error.error_code, details=error.details, exc_info=error)
    return JSONResponse(
        status_code=error.http_status,
        content=_error_body(error.error_code, error.message, error.details),
    )


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    details: dict[str, Any] = {}
    if isinstance(exc, ValidationError):
        details = {"fields": [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]}
    logger.bind(path=request.url.path).warning(ERR_VALIDATION, details=details)
    return JSONResponse(
        status_code=HTTP_STATUS_UNPROCESSABLE,
        content=_error_body(ERR_VALIDATION, ERROR_MESSAGES[ERR_VALIDATION], details),
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """The traceback is logged and never returned in the body."""
    logger.bind(path=request.url.path).error(ERR_INTERNAL, exc_info=exc)
    return JSONResponse(
        status_code=HTTP_STATUS_INTERNAL,
        content=_error_body(ERR_INTERNAL, ERROR_MESSAGES[ERR_INTERNAL], {}),
    )
