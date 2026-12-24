"""Domain exceptions and uniform FastAPI error handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class LinguaBridgeError(Exception):
    """Base application exception with HTTP status code."""

    def __init__(self, message: str, status_code: int = 400, code: str = "app_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class NotFoundError(LinguaBridgeError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, status_code=404, code="not_found")


class ConsentRequiredError(LinguaBridgeError):
    def __init__(self, message: str = "User consent is required before processing.") -> None:
        super().__init__(message, status_code=403, code="consent_required")


class GeminiNotConfiguredError(LinguaBridgeError):
    def __init__(
        self,
        message: str = "Gemini API key is not configured on the backend server.",
    ) -> None:
        super().__init__(message, status_code=503, code="gemini_not_configured")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(LinguaBridgeError)
    async def _domain_error_handler(_request: Request, exc: LinguaBridgeError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )
