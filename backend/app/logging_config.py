"""
AXIOM Urban V3.0 - Logging Configuration

Structured JSON logging with request context.
"""

import json
import inspect
import logging
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


# Context variables for request tracking
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
job_id_var: ContextVar[Optional[str]] = ContextVar("job_id", default=None)


def get_request_id() -> Optional[str]:
    """Get current request ID from context."""
    return request_id_var.get()


def set_request_id(request_id: Optional[str] = None) -> str:
    """Set request ID in context, generating one if not provided."""
    if request_id is None:
        request_id = str(uuid.uuid4())
    request_id_var.set(request_id)
    return request_id


def get_job_id() -> Optional[str]:
    """Get current job ID from context."""
    return job_id_var.get()


def set_job_id(job_id: str) -> None:
    """Set job ID in context."""
    job_id_var.set(job_id)


class JSONFormatter(logging.Formatter):
    """Format log records as JSON."""
    
    # Standard fields to exclude from extras
    STANDARD_FIELDS = {
        "name", "msg", "args", "created", "filename", "funcName",
        "levelname", "levelno", "lineno", "module", "pathname",
        "process", "processName", "relativeCreated", "thread",
        "threadName", "exc_info", "exc_text", "stack_info",
        "message", "msecs",
    }
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON string."""
        # Base log data
        log_data: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%S.%f"
            )[:-3] + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add context IDs
        request_id = get_request_id()
        if request_id:
            log_data["request_id"] = request_id
        
        job_id = get_job_id()
        if job_id:
            log_data["job_id"] = job_id
        
        # Add source location for errors
        if record.levelno >= logging.ERROR:
            log_data["source"] = {
                "file": record.filename,
                "line": record.lineno,
                "function": record.funcName,
            }
        
        # Add exception info
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        extras = {}
        for key, value in record.__dict__.items():
            if key not in self.STANDARD_FIELDS and not key.startswith("_"):
                try:
                    json.dumps(value)  # Test serializable
                    extras[key] = value
                except (TypeError, ValueError):
                    extras[key] = str(value)
        
        if extras:
            log_data["extra"] = extras
        
        return json.dumps(log_data)


class ConsoleFormatter(logging.Formatter):
    """Format log records for console with colors."""
    
    COLORS = {
        logging.DEBUG: "\033[36m",    # Cyan
        logging.INFO: "\033[32m",     # Green
        logging.WARNING: "\033[33m",  # Yellow
        logging.ERROR: "\033[31m",    # Red
        logging.CRITICAL: "\033[35m", # Magenta
    }
    RESET = "\033[0m"
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors."""
        color = self.COLORS.get(record.levelno, "")
        
        # Build prefix with context
        parts = []
        
        request_id = get_request_id()
        if request_id:
            parts.append(f"req={request_id[:8]}")
        
        job_id = get_job_id()
        if job_id:
            parts.append(f"job={job_id[:8]}")
        
        prefix = " ".join(parts)
        if prefix:
            prefix = f"[{prefix}] "
        
        timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        level = record.levelname
        
        return f"{timestamp} {color}{level}{self.RESET} {prefix}{record.name}: {record.getMessage()}"


class LoggerAdapter(logging.LoggerAdapter):
    """Logger adapter that adds context to logs."""
    
    def process(self, msg: str, kwargs: dict) -> tuple[str, dict]:
        """Add context variables to extra."""
        extra = kwargs.get("extra", {})
        
        request_id = get_request_id()
        if request_id:
            extra["request_id"] = request_id
        
        job_id = get_job_id()
        if job_id:
            extra["job_id"] = job_id
        
        kwargs["extra"] = extra
        return msg, kwargs


def get_logger(name: str) -> LoggerAdapter:
    """Get a logger with context adapter."""
    return LoggerAdapter(logging.getLogger(name), {})


def setup_logging(
    log_level: str = "INFO",
    log_format: str = "console",
) -> None:
    """
    Configure logging for the application.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_format: Format type ('json' or 'console')
    """
    level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Create handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    
    # Set formatter
    if log_format == "json":
        handler.setFormatter(JSONFormatter())
    else:
        handler.setFormatter(ConsoleFormatter())
    
    root_logger.addHandler(handler)
    
    # Quiet third-party loggers
    for logger_name in ["uvicorn", "uvicorn.access", "httpx", "httpcore"]:
        logging.getLogger(logger_name).setLevel(logging.WARNING)


class RequestLoggingMiddleware:
    """Middleware to log requests and set context."""
    
    def __init__(self, app: ASGIApp):
        self.app = app
        self.logger = get_logger(__name__)
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Process request and set context."""
        if scope["type"] != "http":
            result = self.app(scope, receive, send)
            if inspect.isawaitable(result):
                await result
            return
        
        # Extract request ID from header or generate
        headers = dict(scope.get("headers", []))
        request_id = headers.get(b"x-request-id", b"").decode() or None
        set_request_id(request_id)
        
        try:
            result = self.app(scope, receive, send)
            if inspect.isawaitable(result):
                await result
        finally:
            # Clear context
            request_id_var.set(None)
            job_id_var.set(None)
