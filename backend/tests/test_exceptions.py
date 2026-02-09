"""
AXIOM Urban V2.0 - Exception Handling Tests

Tests for TASK-10.3: Error Response Standardization

Run with: pytest tests/test_exceptions.py -v
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.exceptions import (
    AXIOMException,
    AnalysisNotFoundError,
    AnalysisAlreadyExistsError,
    AnalysisInProgressError,
    AnalysisFailedError,
    ResultsNotReadyError,
    ValidationError,
    InvalidCoordinatesError,
    InvalidRadiusError,
    ExternalServiceError,
    OverpassAPIError,
    PhysicsEngineError,
    GeminiAPIError,
    DatabaseError,
    DatabaseConnectionError,
    RateLimitExceededError,
    ErrorResponse,
    axiom_exception_handler,
    http_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
    register_exception_handlers,
)
from app.logging_config import set_request_id, request_id_var


# ============================================================================
# Exception Class Tests
# ============================================================================

class TestAXIOMExceptionBase:
    """Tests for base AXIOM exception class."""
    
    def test_axiom_exception_has_required_attributes(self):
        """Verify base exception has detail, error_code, status_code."""
        exc = AXIOMException(
            detail="Test error message",
            error_code="TEST_ERROR",
            status_code=400,
        )
        
        assert exc.detail == "Test error message"
        assert exc.error_code == "TEST_ERROR"
        assert exc.status_code == 400
    
    def test_axiom_exception_defaults(self):
        """Verify default values for error_code and status_code."""
        exc = AXIOMException(detail="Error")
        
        assert exc.error_code == "INTERNAL_ERROR"
        assert exc.status_code == 500
    
    def test_axiom_exception_supports_errors_list(self):
        """Verify exception can contain list of field errors."""
        errors = [
            {"field": "lat", "message": "Invalid latitude"},
            {"field": "lon", "message": "Invalid longitude"},
        ]
        exc = AXIOMException(detail="Validation failed", errors=errors)
        
        assert exc.errors == errors


class TestAnalysisExceptions:
    """Tests for analysis-related exceptions."""
    
    def test_analysis_not_found_error(self):
        """Verify AnalysisNotFoundError format."""
        exc = AnalysisNotFoundError(job_id="abc-123")
        
        assert "abc-123" in exc.detail
        assert exc.error_code == "ANALYSIS_NOT_FOUND"
        assert exc.status_code == 404
    
    def test_analysis_already_exists_error(self):
        """Verify AnalysisAlreadyExistsError format."""
        exc = AnalysisAlreadyExistsError(job_id="abc-123")
        
        assert "abc-123" in exc.detail
        assert exc.error_code == "ANALYSIS_ALREADY_EXISTS"
        assert exc.status_code == 409
    
    def test_analysis_in_progress_error(self):
        """Verify AnalysisInProgressError format."""
        exc = AnalysisInProgressError(job_id="abc-123")
        
        assert "in progress" in exc.detail.lower()
        assert exc.error_code == "ANALYSIS_IN_PROGRESS"
        assert exc.status_code == 409
    
    def test_analysis_failed_error(self):
        """Verify AnalysisFailedError includes reason."""
        exc = AnalysisFailedError(job_id="abc-123", reason="gRPC timeout")
        
        assert "abc-123" in exc.detail
        assert "gRPC timeout" in exc.detail
        assert exc.error_code == "ANALYSIS_FAILED"
        assert exc.status_code == 500
    
    def test_results_not_ready_error(self):
        """Verify ResultsNotReadyError includes status."""
        exc = ResultsNotReadyError(job_id="abc-123", status="running")
        
        assert "running" in exc.detail
        assert exc.error_code == "RESULTS_NOT_READY"
        assert exc.status_code == 404


class TestValidationExceptions:
    """Tests for validation exceptions."""
    
    def test_validation_error_basic(self):
        """Verify ValidationError base class."""
        exc = ValidationError(detail="Invalid input")
        
        assert exc.error_code == "VALIDATION_ERROR"
        assert exc.status_code == 422
    
    def test_invalid_coordinates_error(self):
        """Verify InvalidCoordinatesError format."""
        exc = InvalidCoordinatesError(lat=999, lon=-200)
        
        assert "999" in exc.detail
        assert "-200" in exc.detail
        assert exc.errors is not None
        assert len(exc.errors) == 2
    
    def test_invalid_radius_error(self):
        """Verify InvalidRadiusError format."""
        exc = InvalidRadiusError(radius_m=100)
        
        assert "100" in exc.detail
        assert "50" in exc.detail  # Minimum
        assert "1500" in exc.detail  # Maximum


class TestExternalServiceExceptions:
    """Tests for external service exceptions."""
    
    def test_external_service_error_base(self):
        """Verify ExternalServiceError format."""
        exc = ExternalServiceError(service="TestService", detail="Connection refused")
        
        assert "TestService" in exc.detail
        assert "Connection refused" in exc.detail
        assert exc.status_code == 503
    
    def test_overpass_api_error(self):
        """Verify OverpassAPIError has correct code."""
        exc = OverpassAPIError(detail="Timeout")
        
        assert exc.error_code == "OVERPASS_API_ERROR"
        assert "OpenStreetMap" in exc.detail
    
    def test_physics_engine_error(self):
        """Verify PhysicsEngineError has correct code."""
        exc = PhysicsEngineError(detail="gRPC failed")
        
        assert exc.error_code == "PHYSICS_ENGINE_ERROR"
        assert "Physics Engine" in exc.detail
    
    def test_gemini_api_error(self):
        """Verify GeminiAPIError has correct code."""
        exc = GeminiAPIError(detail="Rate limited")
        
        assert exc.error_code == "GEMINI_API_ERROR"
        assert "Gemini AI" in exc.detail


class TestDatabaseExceptions:
    """Tests for database exceptions."""
    
    def test_database_error(self):
        """Verify DatabaseError format."""
        exc = DatabaseError(detail="Connection pool exhausted")
        
        assert "Connection pool exhausted" in exc.detail
        assert exc.error_code == "DATABASE_ERROR"
        assert exc.status_code == 503
    
    def test_database_connection_error(self):
        """Verify DatabaseConnectionError format."""
        exc = DatabaseConnectionError()
        
        assert "connect" in exc.detail.lower()
        assert exc.error_code == "DATABASE_CONNECTION_ERROR"


class TestRateLimitException:
    """Tests for rate limit exception."""
    
    def test_rate_limit_exceeded_default(self):
        """Verify RateLimitExceededError with default retry."""
        exc = RateLimitExceededError()
        
        assert exc.retry_after_sec == 60
        assert exc.error_code == "RATE_LIMIT_EXCEEDED"
        assert exc.status_code == 429
    
    def test_rate_limit_exceeded_custom_retry(self):
        """Verify RateLimitExceededError with custom retry."""
        exc = RateLimitExceededError(retry_after_sec=120)
        
        assert exc.retry_after_sec == 120
        assert "120" in exc.detail


# ============================================================================
# ErrorResponse Model Tests
# ============================================================================

class TestErrorResponseModel:
    """Tests for ErrorResponse Pydantic model."""
    
    def test_error_response_required_fields(self):
        """Verify ErrorResponse requires detail and error_code."""
        response = ErrorResponse(
            detail="Something went wrong",
            error_code="SOME_ERROR",
        )
        
        assert response.detail == "Something went wrong"
        assert response.error_code == "SOME_ERROR"
    
    def test_error_response_optional_fields(self):
        """Verify optional fields are included when provided."""
        response = ErrorResponse(
            detail="Validation failed",
            error_code="VALIDATION_ERROR",
            request_id="req-123",
            errors=[{"field": "lat", "message": "Invalid"}],
        )
        
        assert response.request_id == "req-123"
        assert len(response.errors) == 1
    
    def test_error_response_serialization(self):
        """Verify ErrorResponse serializes correctly."""
        response = ErrorResponse(
            detail="Error",
            error_code="TEST",
            request_id="req-123",
        )
        
        data = response.model_dump(exclude_none=True)
        
        assert "detail" in data
        assert "error_code" in data
        assert "request_id" in data
        assert "errors" not in data  # None excluded


# ============================================================================
# Exception Handler Tests
# ============================================================================

class TestExceptionHandlers:
    """Tests for FastAPI exception handlers."""
    
    @pytest.mark.asyncio
    async def test_axiom_exception_handler_format(self):
        """Verify axiom_exception_handler returns correct format."""
        exc = AnalysisNotFoundError(job_id="test-123")
        
        # Mock request
        mock_request = MagicMock()
        mock_request.url.path = "/api/v1/analysis/test-123"
        
        # Set request ID
        set_request_id("req-abc")
        
        try:
            response = await axiom_exception_handler(mock_request, exc)
            
            assert response.status_code == 404
            
            import json
            body = json.loads(response.body)
            
            assert body["detail"] == exc.detail
            assert body["error_code"] == "ANALYSIS_NOT_FOUND"
            assert body["request_id"] == "req-abc"
        finally:
            request_id_var.set(None)
    
    @pytest.mark.asyncio
    async def test_rate_limit_handler_includes_retry_header(self):
        """Verify rate limit response includes Retry-After header."""
        exc = RateLimitExceededError(retry_after_sec=45)
        
        mock_request = MagicMock()
        mock_request.url.path = "/api/v1/analysis"
        
        response = await axiom_exception_handler(mock_request, exc)
        
        assert response.status_code == 429
        assert response.headers.get("Retry-After") == "45"
    
    @pytest.mark.asyncio
    async def test_http_exception_handler_format(self):
        """Verify http_exception_handler uses standard format."""
        exc = HTTPException(status_code=404, detail="Not found")
        
        mock_request = MagicMock()
        mock_request.url.path = "/test"
        
        response = await http_exception_handler(mock_request, exc)
        
        assert response.status_code == 404
        
        import json
        body = json.loads(response.body)
        
        assert body["error_code"] == "NOT_FOUND"
        assert body["detail"] == "Not found"
    
    @pytest.mark.asyncio
    async def test_http_exception_maps_status_codes(self):
        """Verify status codes are mapped to correct error codes."""
        status_code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMIT_EXCEEDED",
            500: "INTERNAL_ERROR",
            503: "SERVICE_UNAVAILABLE",
        }
        
        mock_request = MagicMock()
        mock_request.url.path = "/test"
        
        for status_code, expected_error_code in status_code_map.items():
            exc = HTTPException(status_code=status_code, detail="Test")
            response = await http_exception_handler(mock_request, exc)
            
            import json
            body = json.loads(response.body)
            
            assert body["error_code"] == expected_error_code, \
                f"Status {status_code} should map to {expected_error_code}"
    
    @pytest.mark.asyncio
    async def test_validation_exception_handler_extracts_errors(self):
        """Verify validation handler extracts field errors."""
        # Mock Pydantic validation error
        mock_exc = MagicMock()
        mock_exc.errors.return_value = [
            {"loc": ("body", "lat"), "msg": "value is not a valid float", "type": "type_error.float"},
            {"loc": ("body", "radius_m"), "msg": "ensure this value is greater than 500", "type": "value_error.number.not_gt"},
        ]
        
        mock_request = MagicMock()
        mock_request.url.path = "/test"
        
        response = await validation_exception_handler(mock_request, mock_exc)
        
        assert response.status_code == 422
        
        import json
        body = json.loads(response.body)
        
        assert body["error_code"] == "VALIDATION_ERROR"
        assert "errors" in body
        assert len(body["errors"]) == 2
    
    @pytest.mark.asyncio
    async def test_generic_exception_handler_hides_details(self):
        """Verify generic handler doesn't expose internal details."""
        exc = ValueError("Internal implementation detail")
        
        mock_request = MagicMock()
        mock_request.url.path = "/test"
        mock_request.method = "POST"
        
        with patch('app.exceptions.logger'):
            response = await generic_exception_handler(mock_request, exc)
        
        assert response.status_code == 500
        
        import json
        body = json.loads(response.body)
        
        # Should NOT expose internal error message
        assert "Internal implementation detail" not in body["detail"]
        assert body["error_code"] == "INTERNAL_ERROR"


# ============================================================================
# Exception Handler Registration Tests
# ============================================================================

class TestExceptionHandlerRegistration:
    """Tests for exception handler registration."""
    
    def test_register_exception_handlers(self):
        """Verify all handlers are registered with app."""
        mock_app = MagicMock()
        
        register_exception_handlers(mock_app)
        
        # Should register multiple handlers
        assert mock_app.add_exception_handler.call_count >= 3
        
        # Check specific handlers were registered
        registered_exceptions = [
            call[0][0] for call in mock_app.add_exception_handler.call_args_list
        ]
        
        assert AXIOMException in registered_exceptions
        assert HTTPException in registered_exceptions
        assert Exception in registered_exceptions


# ============================================================================
# Integration-style Tests
# ============================================================================

class TestErrorResponseIntegration:
    """Integration tests for error responses through the API."""
    
    def test_all_custom_exceptions_have_unique_error_codes(self):
        """Verify each exception type has unique error_code."""
        exceptions = [
            AnalysisNotFoundError(job_id="x"),
            AnalysisAlreadyExistsError(job_id="x"),
            AnalysisInProgressError(job_id="x"),
            AnalysisFailedError(job_id="x", reason="y"),
            ResultsNotReadyError(job_id="x", status="y"),
            InvalidCoordinatesError(lat=0, lon=0),
            InvalidRadiusError(radius_m=0),
            OverpassAPIError(detail="x"),
            PhysicsEngineError(detail="x"),
            GeminiAPIError(detail="x"),
            DatabaseConnectionError(),
            RateLimitExceededError(),
        ]
        
        error_codes = [exc.error_code for exc in exceptions]
        
        # All should be unique (no duplicates)
        assert len(error_codes) == len(set(error_codes)), \
            f"Duplicate error codes found: {error_codes}"
    
    def test_all_exceptions_inherit_from_axiom_exception(self):
        """Verify all custom exceptions inherit from AXIOMException."""
        exception_classes = [
            AnalysisNotFoundError,
            AnalysisAlreadyExistsError,
            AnalysisInProgressError,
            AnalysisFailedError,
            ResultsNotReadyError,
            ValidationError,
            InvalidCoordinatesError,
            InvalidRadiusError,
            ExternalServiceError,
            OverpassAPIError,
            PhysicsEngineError,
            GeminiAPIError,
            DatabaseError,
            DatabaseConnectionError,
            RateLimitExceededError,
        ]
        
        for exc_class in exception_classes:
            assert issubclass(exc_class, AXIOMException), \
                f"{exc_class.__name__} should inherit from AXIOMException"
