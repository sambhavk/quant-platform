"""FastAPI application factory (S-4). The API process enqueues jobs; it never
trains or backtests inline."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.config.logging_config import configure_logging
from app.config.settings import Settings, get_settings
from app.config.tracing import configure_tracing
from app.exception_handlers.domain_error_handler import (
    handle_domain_error,
    handle_unexpected_error,
    handle_validation_error,
)
from app.exceptions.domain_error import DomainError

APP_TITLE = "Quant Research & Backtesting Platform"
APP_VERSION = "0.1.0"


def create_app(settings: Settings | None = None) -> FastAPI:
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
    app.add_exception_handler(Exception, handle_unexpected_error)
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
