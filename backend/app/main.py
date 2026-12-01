"""FastAPI application factory (S-4). The API process enqueues jobs; it never
trains or backtests inline."""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.config.database import get_session_factory
from app.config.logging_config import configure_logging, get_logger
from app.config.settings import Settings, get_settings
from app.config.tracing import configure_tracing
from app.constants.endpoints import API_PREFIX
from app.constants.errors import ERR_VALIDATION, ERROR_MESSAGES, HTTP_STATUS_UNPROCESSABLE
from app.constants.log_events import HTTP_REQUEST
from app.dependencies import build_dependencies
from app.exception_handlers.domain_error_handler import (
    REQUEST_ID_HEADER,
    handle_domain_error,
    handle_unexpected_error,
    handle_validation_error,
)
from app.exceptions.domain_error import DomainError
from app.routers import (
    catalog_router,
    health_router,
    indicators_router,
    jobs_router,
    market_data_router,
    metrics_router,
    runs_router,
    searches_router,
    strategies_router,
    symbols_router,
    system_router,
)
from app.routers.providers import install_dependencies

APP_TITLE = "Quant Research & Backtesting Platform"
APP_VERSION = "0.1.0"

MILLISECONDS_PER_SECOND = 1000

logger = get_logger(__name__)

API_ROUTERS = (
    symbols_router.router,
    market_data_router.router,
    catalog_router.router,
    indicators_router.router,
    strategies_router.router,
    searches_router.router,
    runs_router.router,
    jobs_router.router,
    metrics_router.router,
    system_router.router,
)


async def handle_request_validation_error(request: Request, exc: Exception) -> JSONResponse:
    """FastAPI raises its own request-validation error, which is not a
    pydantic ValidationError; it is mapped to the one error body of S-8.1 so
    an unknown or malformed field answers ERR_VALIDATION naming the field."""
    fields = (
        [{"loc": list(error["loc"]), "msg": error["msg"]} for error in exc.errors()]
        if isinstance(exc, RequestValidationError)
        else []
    )
    logger.bind(path=request.url.path).warning(ERR_VALIDATION, details={"fields": fields})
    return JSONResponse(
        status_code=HTTP_STATUS_UNPROCESSABLE,
        content={
            "error_code": ERR_VALIDATION,
            "message": ERROR_MESSAGES[ERR_VALIDATION],
            "details": {"fields": fields},
        },
    )


def create_app(
    settings: Settings | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> FastAPI:
    resolved = settings or get_settings()
    configure_logging(resolved)
    configure_tracing(resolved)

    app = FastAPI(title=APP_TITLE, version=APP_VERSION)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[resolved.frontend_origin],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(DomainError, handle_domain_error)
    app.add_exception_handler(ValidationError, handle_validation_error)
    app.add_exception_handler(RequestValidationError, handle_request_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)

    @app.middleware("http")
    async def log_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """The one http.request access record of S-15.1, carrying the
        X-Request-Id the caller sent or one generated for it."""
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
        started = time.perf_counter()
        response = await call_next(request)
        logger.bind(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started) * MILLISECONDS_PER_SECOND, 3),
        ).info(HTTP_REQUEST)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response

    install_dependencies(
        app, build_dependencies(resolved, session_factory or get_session_factory())
    )
    app.include_router(health_router.router)
    for api_router in API_ROUTERS:
        app.include_router(api_router, prefix=API_PREFIX)
    return app


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:application",
        host=settings.api_host,
        port=settings.api_port,
        log_config=None,
    )


application = create_app()


if __name__ == "__main__":
    run()
