"""Application factory.

Errors are mapped once, here: `AppError` carries a semantic code, so the HTTP layer
does not have to guess a status from an exception string.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from credit_audit.api.v1 import audit, jobs, policies
from credit_audit.core.config import get_settings
from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.logging import configure_logging, get_logger

log = get_logger(__name__)

_STATUS_BY_CODE = {
    ErrorCode.PERMISSION_DENIED: 403,
    ErrorCode.JOB_NOT_FOUND: 404,
    ErrorCode.INVALID_STATE: 409,
    ErrorCode.PARSE_UNSUPPORTED: 415,
    ErrorCode.PARSE_FAILED: 422,
    ErrorCode.OCR_UNAVAILABLE: 422,
    ErrorCode.LLM_TIMEOUT: 504,
    ErrorCode.LLM_UNAVAILABLE: 503,
}


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(
        title="CrediAudit",
        version="0.1.0",
        description="Credit application audit agent with field-level evidence.",
    )

    @app.exception_handler(AppError)
    def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        status = _STATUS_BY_CODE.get(exc.code, 500)
        return JSONResponse(status_code=status, content=exc.to_payload())

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "env": settings.env,
            "engine": settings.resolve_engine(),
            "llm_provider": settings.llm_provider,
        }

    app.include_router(audit.router, prefix="/v1")
    app.include_router(jobs.router, prefix="/v1")
    app.include_router(policies.router, prefix="/v1")
    log.info("app created engine=%s", settings.resolve_engine())
    return app


app = create_app()
