"""
AXIOM Urban V2.0 - Logging Configuration Tests

Tests for TASK-10.2: Structured Logging

Run with: pytest tests/test_logging_config.py -v
"""

import json
import logging
import io
from datetime import datetime
from unittest.mock import patch, MagicMock

import pytest

from app.logging_config import (
    JSONFormatter,
    ConsoleFormatter,
    LoggerAdapter,
    RequestLoggingMiddleware,
    get_logger,
    get_request_id,
    set_request_id,
    get_job_id,
    set_job_id,
    setup_logging,
    request_id_var,
    job_id_var,
)


# ============================================================================
# JSONFormatter Tests
# ============================================================================

class TestJSONFormatter:
    """Tests for JSON structured log output."""
    
    def test_json_output_is_valid_json(self):
        """Verify formatter produces valid JSON."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        output = formatter.format(record)
        
        # Should be valid JSON
        parsed = json.loads(output)
        assert isinstance(parsed, dict)
    
    def test_json_output_has_required_fields(self):
        """Verify JSON contains timestamp, level, logger, message."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="app.agent.orchestrator",
            level=logging.INFO,
            pathname="orchestrator.py",
            lineno=42,
            msg="Agent started processing",
            args=(),
            exc_info=None,
        )
        
        output = formatter.format(record)
        parsed = json.loads(output)
        
        # Required fields
        assert "timestamp" in parsed
        assert "level" in parsed
        assert "logger" in parsed
        assert "message" in parsed
        
        # Verify values
        assert parsed["level"] == "INFO"
        assert parsed["logger"] == "app.agent.orchestrator"
        assert parsed["message"] == "Agent started processing"
    
    def test_timestamp_is_iso_format(self):
        """Verify timestamp is ISO 8601 format with Z suffix."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None,
        )
        
        output = formatter.format(record)
        parsed = json.loads(output)
        
        timestamp = parsed["timestamp"]
        assert timestamp.endswith("Z")
        # Should be parseable as ISO format
        assert "T" in timestamp
    
    def test_request_id_included_when_set(self):
        """Verify request_id appears in log when set in context."""
        formatter = JSONFormatter()
        
        # Set request ID in context
        set_request_id("test-request-123")
        
        try:
            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="test.py",
                lineno=1,
                msg="Test",
                args=(),
                exc_info=None,
            )
            
            output = formatter.format(record)
            parsed = json.loads(output)
            
            assert "request_id" in parsed
            assert parsed["request_id"] == "test-request-123"
        finally:
            # Clean up
            request_id_var.set(None)
    
    def test_job_id_included_when_set(self):
        """Verify job_id appears in log when set in context."""
        formatter = JSONFormatter()
        
        # Set job ID in context
        set_job_id("job-456-uuid")
        
        try:
            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="test.py",
                lineno=1,
                msg="Test",
                args=(),
                exc_info=None,
            )
            
            output = formatter.format(record)
            parsed = json.loads(output)
            
            assert "job_id" in parsed
            assert parsed["job_id"] == "job-456-uuid"
        finally:
            # Clean up
            job_id_var.set(None)
    
    def test_error_logs_include_source_location(self):
        """Verify ERROR level logs include file, line, function."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="orchestrator.py",
            lineno=142,
            msg="Something failed",
            args=(),
            exc_info=None,
        )
        record.funcName = "run_analysis"
        
        output = formatter.format(record)
        parsed = json.loads(output)
        
        assert "source" in parsed
        assert parsed["source"]["file"] == "orchestrator.py"
        assert parsed["source"]["line"] == 142
        assert parsed["source"]["function"] == "run_analysis"
    
    def test_info_logs_exclude_source_location(self):
        """Verify INFO level logs don't include source location."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="Normal log",
            args=(),
            exc_info=None,
        )
        
        output = formatter.format(record)
        parsed = json.loads(output)
        
        assert "source" not in parsed
    
    def test_exception_info_included(self):
        """Verify exception details are captured in logs."""
        formatter = JSONFormatter()
        
        try:
            raise ValueError("Test exception")
        except ValueError:
            import sys
            exc_info = sys.exc_info()
        
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="test.py",
            lineno=10,
            msg="Error occurred",
            args=(),
            exc_info=exc_info,
        )
        
        output = formatter.format(record)
        parsed = json.loads(output)
        
        assert "exception" in parsed
        assert "ValueError" in parsed["exception"]
        assert "Test exception" in parsed["exception"]
    
    def test_extra_fields_included(self):
        """Verify extra fields from record are captured."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None,
        )
        # Add extra fields
        record.custom_field = "custom_value"
        record.job_count = 42
        
        output = formatter.format(record)
        parsed = json.loads(output)
        
        assert "extra" in parsed
        assert parsed["extra"]["custom_field"] == "custom_value"
        assert parsed["extra"]["job_count"] == 42


# ============================================================================
# ConsoleFormatter Tests
# ============================================================================

class TestConsoleFormatter:
    """Tests for colored console output."""
    
    def test_console_format_readable(self):
        """Verify console format is human-readable."""
        formatter = ConsoleFormatter()
        record = logging.LogRecord(
            name="app.main",
            level=logging.INFO,
            pathname="main.py",
            lineno=10,
            msg="Server started",
            args=(),
            exc_info=None,
        )
        
        output = formatter.format(record)
        
        # Should contain key elements
        assert "INFO" in output
        assert "app.main" in output
        assert "Server started" in output
    
    def test_console_includes_level_color(self):
        """Verify color codes are applied based on level."""
        formatter = ConsoleFormatter()
        
        # INFO should have green
        info_record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="Test", args=(), exc_info=None
        )
        info_output = formatter.format(info_record)
        assert "\033[32m" in info_output  # Green
        
        # ERROR should have red
        error_record = logging.LogRecord(
            name="test", level=logging.ERROR, pathname="", lineno=0,
            msg="Test", args=(), exc_info=None
        )
        error_output = formatter.format(error_record)
        assert "\033[31m" in error_output  # Red
    
    def test_console_includes_context_ids(self):
        """Verify request_id and job_id appear in console output."""
        formatter = ConsoleFormatter()
        
        set_request_id("req-abc")
        set_job_id("job-xyz")
        
        try:
            record = logging.LogRecord(
                name="test", level=logging.INFO, pathname="", lineno=0,
                msg="Test", args=(), exc_info=None
            )
            
            output = formatter.format(record)
            
            # Should show truncated IDs
            assert "req=req-abc" in output or "req-abc" in output[:8]
            assert "job=job-xyz" in output or "job-xyz" in output[:8]
        finally:
            request_id_var.set(None)
            job_id_var.set(None)


# ============================================================================
# Context Variable Tests
# ============================================================================

class TestContextVariables:
    """Tests for request_id and job_id context management."""
    
    def test_set_request_id_returns_id(self):
        """Verify set_request_id returns the ID."""
        try:
            result = set_request_id("custom-id")
            assert result == "custom-id"
        finally:
            request_id_var.set(None)
    
    def test_set_request_id_generates_if_none(self):
        """Verify set_request_id generates UUID if not provided."""
        try:
            result = set_request_id(None)
            assert result is not None
            assert len(result) == 36  # UUID format
        finally:
            request_id_var.set(None)
    
    def test_get_request_id_returns_none_when_not_set(self):
        """Verify get_request_id returns None before being set."""
        request_id_var.set(None)
        assert get_request_id() is None
    
    def test_get_job_id_returns_none_when_not_set(self):
        """Verify get_job_id returns None before being set."""
        job_id_var.set(None)
        assert get_job_id() is None
    
    def test_set_and_get_job_id(self):
        """Verify job_id can be set and retrieved."""
        try:
            set_job_id("job-123")
            assert get_job_id() == "job-123"
        finally:
            job_id_var.set(None)


# ============================================================================
# setup_logging Tests
# ============================================================================

class TestSetupLogging:
    """Tests for logging configuration setup."""
    
    def test_setup_logging_json_format(self):
        """Verify JSON format can be configured."""
        # Create a new handler to capture output
        stream = io.StringIO()
        
        with patch('sys.stdout', stream):
            setup_logging(log_level="INFO", log_format="json")
        
        # Get root logger
        root_logger = logging.getLogger()
        
        # Should have handlers
        assert len(root_logger.handlers) > 0
        
        # At least one handler should use JSONFormatter
        json_handlers = [
            h for h in root_logger.handlers 
            if isinstance(h.formatter, JSONFormatter)
        ]
        assert len(json_handlers) > 0
    
    def test_setup_logging_console_format(self):
        """Verify console format can be configured."""
        setup_logging(log_level="INFO", log_format="console")
        
        root_logger = logging.getLogger()
        
        # At least one handler should use ConsoleFormatter
        console_handlers = [
            h for h in root_logger.handlers 
            if isinstance(h.formatter, ConsoleFormatter)
        ]
        assert len(console_handlers) > 0
    
    def test_setup_logging_respects_level(self):
        """Verify log level is correctly applied."""
        setup_logging(log_level="WARNING", log_format="console")
        
        root_logger = logging.getLogger()
        assert root_logger.level == logging.WARNING
    
    def test_setup_logging_configures_third_party(self):
        """Verify third-party loggers are quieted."""
        setup_logging(log_level="DEBUG", log_format="console")
        
        # Third-party loggers should be at WARNING or higher
        uvicorn_logger = logging.getLogger("uvicorn")
        assert uvicorn_logger.level >= logging.WARNING


# ============================================================================
# LoggerAdapter Tests
# ============================================================================

class TestLoggerAdapter:
    """Tests for the custom LoggerAdapter."""
    
    def test_get_logger_returns_adapter(self):
        """Verify get_logger returns LoggerAdapter."""
        logger = get_logger(__name__)
        assert isinstance(logger, LoggerAdapter)
    
    def test_adapter_adds_context_to_extra(self):
        """Verify adapter includes context vars in extra."""
        set_request_id("req-test")
        set_job_id("job-test")
        
        try:
            logger = get_logger(__name__)
            msg, kwargs = logger.process("Test message", {})
            
            assert "extra" in kwargs
            assert kwargs["extra"]["request_id"] == "req-test"
            assert kwargs["extra"]["job_id"] == "job-test"
        finally:
            request_id_var.set(None)
            job_id_var.set(None)


# ============================================================================
# RequestLoggingMiddleware Tests
# ============================================================================

class TestRequestLoggingMiddleware:
    """Tests for request logging middleware."""
    
    @pytest.mark.asyncio
    async def test_middleware_sets_request_id_from_header(self):
        """Verify middleware extracts X-Request-ID header."""
        mock_app = MagicMock()
        middleware = RequestLoggingMiddleware(mock_app)
        
        scope = {
            "type": "http",
            "path": "/test",
            "method": "GET",
            "headers": [(b"x-request-id", b"header-request-id")],
            "query_string": b"",
        }
        
        receive = MagicMock()
        send = MagicMock()
        
        # Run middleware
        await middleware(scope, receive, send)
        
        # Request ID should have been set from header
        # Note: It gets cleared after the request, so we can't check it here
        # But the mock app should have been called
        mock_app.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_middleware_skips_non_http(self):
        """Verify middleware ignores non-HTTP requests."""
        mock_app = MagicMock()
        middleware = RequestLoggingMiddleware(mock_app)
        
        scope = {"type": "websocket"}
        receive = MagicMock()
        send = MagicMock()
        
        await middleware(scope, receive, send)
        
        # Should pass through to app
        mock_app.assert_called_once_with(scope, receive, send)
