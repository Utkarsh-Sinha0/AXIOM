"""
AXIOM Urban V2.0 - Custom Exceptions and Error Handling

Provides consistent error response format across the API:
{
    "detail": "Human-readable error message",
    "error_code": "SPECIFIC_ERROR_CODE",
    "request_id": "correlation-id-123"
}
"""

import logging
from typing import Any, Optional

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.logging import get_request_id

logger = logging.getLogger(__name__)


class ErrorResponse(BaseModel):
    """Standard error response model."""
    detail: str
    error_code: str
    request_id: Optional[str] = None
    errors: Optional[list[dict[str, Any]]] = None


class AXIOMException(Exception):
    """Base exception for AXIOM application errors."""
    
    def __init__(
        self,
        detail: str,
        error_code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        errors: Optional[list[dict[str, Any]]] = None,
    ):
        self.detail = detail
        self.error_code = error_code
        self.status_code = status_code
        self.errors = errors
        super().__init__(detail)


# Analysis-related exceptions
class AnalysisNotFoundError(AXIOMException):
    """Raised when an analysis job is not found."""
    
    def __init__(self, job_id: str):
        super().__init__(
            detail=f"Analysis job '{job_id}' not found",
            error_code="ANALYSIS_NOT_FOUND",
            status_code=404,
        )


class AnalysisAlreadyExistsError(AXIOMException):
    """Raised when trying to create a duplicate analysis."""
    
    def __init__(self, job_id: str):
        super().__init__(
            detail=f"Analysis job '{job_id}' already exists",
            error_code="ANALYSIS_ALREADY_EXISTS",
            status_code=409,
        )


class AnalysisInProgressError(AXIOMException):
    """Raised when trying to modify a running analysis."""
    
    def __init__(self, job_id: str):
        super().__init__(
            detail=f"Analysis job '{job_id}' is currently in progress",
            error_code="ANALYSIS_IN_PROGRESS",
            status_code=409,
        )


class AnalysisFailedError(AXIOMException):
    """Raised when analysis execution fails."""
    
    def __init__(self, job_id: str, reason: str):
        super().__init__(
            detail=f"Analysis job '{job_id}' failed: {reason}",
            error_code="ANALYSIS_FAILED",
            status_code=500,
        )


class ResultsNotReadyError(AXIOMException):
    """Raised when results are requested before completion."""
    
    def __init__(self, job_id: str, status: str):
        super().__init__(
            detail=f"Results for job '{job_id}' not ready. Current status: {status}",
            error_code="RESULTS_NOT_READY",
            status_code=404,
        )


# Validation exceptions
class ValidationError(AXIOMException):
    """Raised for input validation errors."""
    
    def __init__(self, detail: str, errors: Optional[list[dict[str, Any]]] = None):
        super().__init__(
            detail=detail,
            error_code="VALIDATION_ERROR",
            status_code=422,
            errors=errors,
        )


class InvalidCoordinatesError(ValidationError):
    """Raised for invalid geographic coordinates."""
    
    def __init__(self, lat: float, lon: float):
        super().__init__(
            detail=f"Invalid coordinates: lat={lat}, lon={lon}. "
                   f"Latitude must be -90 to 90, longitude must be -180 to 180.",
            errors=[
                {"field": "lat", "message": "Must be between -90 and 90"},
                {"field": "lon", "message": "Must be between -180 and 180"},
            ]
        )
        self.error_code = "INVALID_COORDINATES"


class InvalidRadiusError(ValidationError):
    """Raised for invalid radius values."""
    
    def __init__(self, radius_m: int):
        super().__init__(
            detail=f"Invalid radius: {radius_m}m. Must be between 50 and 1500 meters.",
            errors=[
                {"field": "radius_m", "message": "Must be between 50 and 1500"}
            ]
        )
        self.error_code = "INVALID_RADIUS"


# External service exceptions
class ExternalServiceError(AXIOMException):
    """Base exception for external service failures."""
    
    def __init__(self, service: str, detail: str):
        super().__init__(
            detail=f"{service} service error: {detail}",
            error_code="EXTERNAL_SERVICE_ERROR",
            status_code=503,
        )


class OverpassAPIError(ExternalServiceError):
    """Raised when OpenStreetMap Overpass API fails."""
    
    def __init__(self, detail: str):
        super().__init__(service="OpenStreetMap", detail=detail)
        self.error_code = "OVERPASS_API_ERROR"


class PhysicsEngineError(ExternalServiceError):
    """Raised when Physics gRPC service fails."""
    
    def __init__(self, detail: str):
        super().__init__(service="Physics Engine", detail=detail)
        self.error_code = "PHYSICS_ENGINE_ERROR"


class GeminiAPIError(ExternalServiceError):
    """Raised when Gemini API fails."""
    
    def __init__(self, detail: str):
        super().__init__(service="Gemini AI", detail=detail)
        self.error_code = "GEMINI_API_ERROR"


# Database exceptions
class DatabaseError(AXIOMException):
    """Raised for database-related errors."""
    
    def __init__(self, detail: str):
        super().__init__(
            detail=f"Database error: {detail}",
            error_code="DATABASE_ERROR",
            status_code=503,
        )


class DatabaseConnectionError(DatabaseError):
    """Raised when database connection fails."""
    
    def __init__(self):
        super().__init__(detail="Unable to connect to database")
        self.error_code = "DATABASE_CONNECTION_ERROR"


# Rate limiting exceptions
class RateLimitExceededError(AXIOMException):
    """Raised when rate limit is exceeded."""
    
    def __init__(self, retry_after_sec: int = 60):
        self.retry_after_sec = retry_after_sec
        super().__init__(
            detail=f"Rate limit exceeded. Please retry after {retry_after_sec} seconds.",
            error_code="RATE_LIMIT_EXCEEDED",
            status_code=429,
        )


# Exception handlers for FastAPI
async def axiom_exception_handler(
    request: Request,
    exc: AXIOMException
) -> JSONResponse:
    """Handle AXIOM custom exceptions."""
    request_id = get_request_id()
    
    # Log the error
    logger.warning(
        f"AXIOM exception: {exc.error_code} - {exc.detail}",
        extra={
            "error_code": exc.error_code,
            "status_code": exc.status_code,
            "path": request.url.path,
        }
    )
    
    response = ErrorResponse(
        detail=exc.detail,
        error_code=exc.error_code,
        request_id=request_id,
        errors=exc.errors,
    )
    
    headers = {}
    if isinstance(exc, RateLimitExceededError):
        headers["Retry-After"] = str(exc.retry_after_sec)
    
    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(exclude_none=True),
        headers=headers,
    )


async def http_exception_handler(
    request: Request,
    exc: HTTPException
) -> JSONResponse:
    """Handle FastAPI HTTPException with consistent format."""
    request_id = get_request_id()
    
    # Map status codes to error codes
    error_code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        408: "REQUEST_TIMEOUT",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMIT_EXCEEDED",
        500: "INTERNAL_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
        504: "GATEWAY_TIMEOUT",
    }
    
    error_code = error_code_map.get(exc.status_code, "UNKNOWN_ERROR")
    
    response = ErrorResponse(
        detail=str(exc.detail),
        error_code=error_code,
        request_id=request_id,
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(exclude_none=True),
    )


async def validation_exception_handler(
    request: Request,
    exc: Exception  # RequestValidationError from pydantic
) -> JSONResponse:
    """Handle Pydantic validation errors with consistent format."""
    request_id = get_request_id()
    
    # Extract validation errors
    errors = []
    if hasattr(exc, "errors"):
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error.get("loc", [])),
                "message": error.get("msg", "Invalid value"),
                "type": error.get("type", "value_error"),
            })
    
    response = ErrorResponse(
        detail="Request validation failed",
        error_code="VALIDATION_ERROR",
        request_id=request_id,
        errors=errors,
    )
    
    return JSONResponse(
        status_code=422,
        content=response.model_dump(exclude_none=True),
    )


async def generic_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """Handle unexpected exceptions."""
    request_id = get_request_id()
    
    # Log the full exception
    logger.exception(
        f"Unhandled exception: {type(exc).__name__}: {exc}",
        extra={
            "path": request.url.path,
            "method": request.method,
        }
    )
    
    response = ErrorResponse(
        detail="An unexpected error occurred. Please try again later.",
        error_code="INTERNAL_ERROR",
        request_id=request_id,
    )
    
    return JSONResponse(
        status_code=500,
        content=response.model_dump(exclude_none=True),
    )


def register_exception_handlers(app) -> None:
    """Register all exception handlers with the FastAPI application."""
    from fastapi.exceptions import RequestValidationError
    
    app.add_exception_handler(AXIOMException, axiom_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
