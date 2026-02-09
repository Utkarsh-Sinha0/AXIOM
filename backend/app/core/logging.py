"""
AXIOM Urban V2.0 - Structured Logging Configuration

Implements JSON structured logging for production environments with:
- Request ID correlation
- Job ID tracking for agent logs
- Configurable log levels
- Console and file output options
"""

import json
import inspect
import logging
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Optional

# Context variables for request/job correlation
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
job_id_var: ContextVar[Optional[str]] = ContextVar("job_id", default=None)


def get_request_id() -> Optional[str]:
    """Get the current request ID from context."""
    return request_id_var.get()


def set_request_id(request_id: Optional[str] = None) -> str:
    """Set request ID in context. Generates one if not provided."""
    if request_id is None:
        request_id = str(uuid.uuid4())
    request_id_var.set(request_id)
    return request_id


def get_job_id() -> Optional[str]:
    """Get the current job ID from context."""
    return job_id_var.get()


def set_job_id(job_id: Optional[str]) -> None:
    """Set job ID in context for agent logging."""
    job_id_var.set(job_id)


class JSONFormatter(logging.Formatter):
    """
    JSON formatter for structured logging.
    
    Output format:
    {
        "timestamp": "2024-01-15T10:30:00.123Z",
        "level": "INFO",
        "logger": "app.agent.orchestrator",
        "message": "Agent started",
        "request_id": "abc-123",
        "job_id": "def-456",
        "extra": {...}
    }
    """
    
    # Fields that are already handled or should be excluded
    RESERVED_ATTRS = {
        "name", "msg", "args", "created", "filename", "funcName",
        "levelname", "levelno", "lineno", "module", "msecs",
        "pathname", "process", "processName", "relativeCreated",
        "stack_info", "exc_info", "exc_text", "thread", "threadName",
        "taskName", "message"
    }

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        # Build the base log entry
        log_entry: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add context variables if set
        request_id = get_request_id()
        if request_id:
            log_entry["request_id"] = request_id
            
        job_id = get_job_id()
        if job_id:
            log_entry["job_id"] = job_id
        
        # Add source location for errors
        if record.levelno >= logging.ERROR:
            log_entry["source"] = {
                "file": record.filename,
                "line": record.lineno,
                "function": record.funcName,
            }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add any extra fields from the record
        extra = {}
        for key, value in record.__dict__.items():
            if key not in self.RESERVED_ATTRS:
                try:
                    # Ensure the value is JSON serializable
                    json.dumps(value)
                    extra[key] = value
                except (TypeError, ValueError):
                    extra[key] = str(value)
        
        if extra:
            log_entry["extra"] = extra
        
        return json.dumps(log_entry, default=str, ensure_ascii=False)


class ConsoleFormatter(logging.Formatter):
    """
    Colored console formatter for development.
    
    Output format:
    2024-01-15 10:30:00 | INFO     | app.main | Message [request_id=abc]
    """
    
    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",    # Cyan
        "INFO": "\033[32m",     # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",    # Red
        "CRITICAL": "\033[35m", # Magenta
    }
    RESET = "\033[0m"
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors for console."""
        # Get color for level
        color = self.COLORS.get(record.levelname, "")
        
        # Format timestamp
        timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        
        # Build context suffix
        context_parts = []
        request_id = get_request_id()
        if request_id:
            context_parts.append(f"req={request_id[:8]}")
        job_id = get_job_id()
        if job_id:
            context_parts.append(f"job={job_id[:8]}")
        
        context = f" [{', '.join(context_parts)}]" if context_parts else ""
        
        # Format message
        message = record.getMessage()
        
        # Build the log line
        log_line = (
            f"{timestamp} | {color}{record.levelname:8}{self.RESET} | "
            f"{record.name} | {message}{context}"
        )
        
        # Add exception info if present
        if record.exc_info:
            log_line += f"\n{self.formatException(record.exc_info)}"
        
        return log_line


def setup_logging(
    log_level: str = "INFO",
    log_format: str = "console",
    log_file: Optional[str] = None,
) -> None:
    """
    Configure application logging.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Output format - "json" for production, "console" for dev
        log_file: Optional file path for logging output
    """
    # Get the root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    
    # Set formatter based on format type
    if log_format.lower() == "json":
        formatter = JSONFormatter()
    else:
        formatter = ConsoleFormatter()
    
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Add file handler if specified
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        # Always use JSON for file logging
        file_handler.setFormatter(JSONFormatter())
        root_logger.addHandler(file_handler)
    
    # Configure third-party loggers
    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("grpc").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)
    
    # Log startup message
    root_logger.info(
        f"Logging configured",
        extra={
            "log_level": log_level,
            "log_format": log_format,
            "log_file": log_file,
        }
    )


class LoggerAdapter(logging.LoggerAdapter):
    """
    Logger adapter that automatically includes context variables.
    
    Usage:
        logger = get_logger(__name__)
        logger.info("Processing started", extra={"items": 10})
    """
    
    def process(self, msg: str, kwargs: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Process log message to include context."""
        extra = kwargs.get("extra", {})
        
        # Add context variables if not already present
        if "request_id" not in extra:
            request_id = get_request_id()
            if request_id:
                extra["request_id"] = request_id
                
        if "job_id" not in extra:
            job_id = get_job_id()
            if job_id:
                extra["job_id"] = job_id
        
        kwargs["extra"] = extra
        return msg, kwargs


def get_logger(name: str) -> LoggerAdapter:
    """
    Get a logger with automatic context handling.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        LoggerAdapter with context variable support
    """
    return LoggerAdapter(logging.getLogger(name), {})


# Request logging middleware helper
class RequestLoggingMiddleware:
    """
    Middleware to set request ID and log requests.
    
    Usage in FastAPI:
        app.add_middleware(RequestLoggingMiddleware)
    """
    
    def __init__(self, app):
        self.app = app
        self.logger = get_logger("app.request")
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            result = self.app(scope, receive, send)
            if inspect.isawaitable(result):
                await result
            return
        
        # Get or generate request ID
        request_id = None
        for header_name, header_value in scope.get("headers", []):
            if header_name == b"x-request-id":
                request_id = header_value.decode("utf-8")
                break
        
        request_id = set_request_id(request_id)
        
        # Log request start
        path = scope.get("path", "")
        method = scope.get("method", "")
        
        self.logger.info(
            f"Request started: {method} {path}",
            extra={
                "method": method,
                "path": path,
                "query_string": scope.get("query_string", b"").decode("utf-8"),
            }
        )
        
        # Track response status
        status_code = None
        
        async def send_wrapper(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message.get("status", 0)
            await send(message)
        
        try:
            result = self.app(scope, receive, send_wrapper)
            if inspect.isawaitable(result):
                await result
        finally:
            # Log request completion
            self.logger.info(
                f"Request completed: {method} {path} -> {status_code}",
                extra={
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                }
            )
            # Clear request context
            request_id_var.set(None)
