"""
AXIOM Urban V3.0 - Prometheus Metrics Collection
Sprint 7: DevOps & Quality Assurance - S7-T6

Implements Prometheus metrics collection for monitoring application performance.
"""

import time
import logging
from typing import Dict, Any, Optional
from contextvars import ContextVar

from prometheus_client import Counter, Histogram, Gauge, Info, CollectorRegistry, generate_latest
from prometheus_client.core import REGISTRY

# Context variables for request correlation
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)

logger = logging.getLogger(__name__)

# Create a custom registry for our metrics
METRICS_REGISTRY = CollectorRegistry()

# Application info
app_info = Info(
    'axiom_urban_info',
    'AXIOM Urban application information',
    registry=METRICS_REGISTRY
)
app_info.info({
    'version': '3.0.0',
    'environment': 'production'
})

# Request metrics
http_requests_total = Counter(
    'axiom_http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code'],
    registry=METRICS_REGISTRY
)

http_request_duration_seconds = Histogram(
    'axiom_http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 25.0, 50.0],
    registry=METRICS_REGISTRY
)

http_request_size_bytes = Histogram(
    'axiom_http_request_size_bytes',
    'HTTP request size in bytes',
    ['method', 'endpoint'],
    buckets=[100, 500, 1000, 5000, 10000, 50000, 100000],
    registry=METRICS_REGISTRY
)

http_response_size_bytes = Histogram(
    'axiom_http_response_size_bytes',
    'HTTP response size in bytes',
    ['method', 'endpoint', 'status_code'],
    buckets=[100, 500, 1000, 5000, 10000, 50000, 100000],
    registry=METRICS_REGISTRY
)

# Database metrics
database_connections_active = Gauge(
    'axiom_database_connections_active',
    'Active database connections',
    registry=METRICS_REGISTRY
)

database_query_duration_seconds = Histogram(
    'axiom_database_query_duration_seconds',
    'Database query duration in seconds',
    ['query_type'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
    registry=METRICS_REGISTRY
)

database_operations_total = Counter(
    'axiom_database_operations_total',
    'Total database operations',
    ['operation', 'table', 'status'],
    registry=METRICS_REGISTRY
)

# Job metrics
jobs_total = Counter(
    'axiom_jobs_total',
    'Total analysis jobs',
    ['status', 'type'],
    registry=METRICS_REGISTRY
)

job_duration_seconds = Histogram(
    'axiom_job_duration_seconds',
    'Job duration in seconds',
    ['job_type'],
    buckets=[30, 60, 120, 300, 600, 1800, 3600, 7200],
    registry=METRICS_REGISTRY
)

jobs_active = Gauge(
    'axiom_jobs_active',
    'Active jobs',
    registry=METRICS_REGISTRY
)

# Physics engine metrics
physics_requests_total = Counter(
    'axiom_physics_requests_total',
    'Total physics engine requests',
    ['method', 'status'],
    registry=METRICS_REGISTRY
)

physics_request_duration_seconds = Histogram(
    'axiom_physics_request_duration_seconds',
    'Physics request duration in seconds',
    ['method'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
    registry=METRICS_REGISTRY
)

# Cache metrics
cache_operations_total = Counter(
    'axiom_cache_operations_total',
    'Total cache operations',
    ['operation', 'cache', 'status'],
    registry=METRICS_REGISTRY
)

cache_size_bytes = Gauge(
    'axiom_cache_size_bytes',
    'Cache size in bytes',
    ['cache_name'],
    registry=METRICS_REGISTRY
)

# Error metrics
errors_total = Counter(
    'axiom_errors_total',
    'Total errors',
    ['error_type', 'component'],
    registry=METRICS_REGISTRY
)

# Business metrics
analysis_requests_total = Counter(
    'axiom_analysis_requests_total',
    'Total analysis requests',
    ['status', 'corridor_type'],
    registry=METRICS_REGISTRY
)

braess_paradox_detected_total = Counter(
    'axiom_braess_paradox_detected_total',
    'Total Braess paradox detections',
    ['risk_level'],
    registry=METRICS_REGISTRY
)

# System metrics
system_cpu_usage_percent = Gauge(
    'axiom_system_cpu_usage_percent',
    'System CPU usage percentage',
    registry=METRICS_REGISTRY
)

system_memory_usage_bytes = Gauge(
    'axiom_system_memory_usage_bytes',
    'System memory usage in bytes',
    registry=METRICS_REGISTRY
)

system_disk_usage_bytes = Gauge(
    'axiom_system_disk_usage_bytes',
    'System disk usage in bytes',
    registry=METRICS_REGISTRY
)


class MetricsMiddleware:
    """
    FastAPI middleware to collect HTTP request metrics.
    
    Usage:
        app.add_middleware(MetricsMiddleware)
    """
    
    def __init__(self, app):
        self.app = app
        self.logger = logging.getLogger("app.metrics")
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        # Extract request information
        method = scope.get("method", "")
        path = scope["path"]
        endpoint = self._get_endpoint(path, method)
        
        # Start timing
        start_time = time.time()
        
        # Track request size
        request_size = 0
        
        async def receive_wrapper():
            nonlocal request_size
            message = await receive()
            if message["type"] == "http.request":
                request_size += message.get("body", b"").__len__()
            return message
        
        # Track response status and size
        status_code = None
        response_size = 0
        
        async def send_wrapper(message):
            nonlocal status_code, response_size
            if message["type"] == "http.response.start":
                status_code = message.get("status", 0)
            elif message["type"] == "http.response.body":
                response_size += len(message.get("body", b""))
            await send(message)
        
        try:
            await self.app(scope, receive_wrapper, send_wrapper)
        finally:
            # Calculate duration
            duration = time.time() - start_time
            
            # Record metrics
            http_requests_total.labels(
                method=method,
                endpoint=endpoint,
                status_code=str(status_code or "unknown")
            ).inc()
            
            http_request_duration_seconds.labels(
                method=method,
                endpoint=endpoint
            ).observe(duration)
            
            http_request_size_bytes.labels(
                method=method,
                endpoint=endpoint
            ).observe(request_size)
            
            http_response_size_bytes.labels(
                method=method,
                endpoint=endpoint,
                status_code=str(status_code or "unknown")
            ).observe(response_size)
            
            # Log slow requests
            if duration > 5.0:
                self.logger.warning(
                    f"Slow request detected",
                    extra={
                        "method": method,
                        "path": path,
                        "endpoint": endpoint,
                        "duration": duration,
                        "status_code": status_code,
                        "request_size": request_size,
                        "response_size": response_size,
                    }
                )
    
    def _get_endpoint(self, path: str, method: str) -> str:
        """Extract endpoint name from path."""
        # Remove query parameters
        path = path.split("?")[0]
        
        # Handle common API patterns
        if path.startswith("/api/v1/"):
            parts = path.split("/")
            if len(parts) >= 3:
                return parts[3] or "unknown"
        
        # Handle health checks
        if path in ["/health", "/ready", "/metrics"]:
            return path[1:]
        
        return "unknown"


class DatabaseMetrics:
    """Database metrics collector."""
    
    def __init__(self):
        self.logger = logging.getLogger("app.metrics.database")
    
    def record_query(self, query_type: str, duration: float, success: bool = True):
        """Record database query metrics."""
        status = "success" if success else "error"
        
        database_query_duration_seconds.labels(query_type=query_type).observe(duration)
        database_operations_total.labels(
            operation="query",
            table="unknown",
            status=status
        ).inc()
        
        if duration > 1.0:
            self.logger.warning(
                f"Slow database query detected",
                extra={
                    "query_type": query_type,
                    "duration": duration,
                    "status": status,
                }
            )
    
    def record_operation(self, operation: str, table: str, success: bool = True):
        """Record database operation metrics."""
        status = "success" if success else "error"
        database_operations_total.labels(
            operation=operation,
            table=table,
            status=status
        ).inc()
    
    def update_connection_count(self, count: int):
        """Update active connection count."""
        database_connections_active.set(count)


class JobMetrics:
    """Job processing metrics collector."""
    
    def __init__(self):
        self.logger = logging.getLogger("app.metrics.jobs")
    
    def record_job_start(self, job_type: str, job_id: str):
        """Record job start."""
        jobs_total.labels(status="started", type=job_type).inc()
        jobs_active.inc()
        
        self.logger.info(
            f"Job started",
            extra={
                "job_type": job_type,
                "job_id": job_id,
                "event": "start",
            }
        )
    
    def record_job_completion(self, job_type: str, job_id: str, duration: float, success: bool = True):
        """Record job completion."""
        status = "completed" if success else "failed"
        jobs_total.labels(status=status, type=job_type).inc()
        jobs_active.dec()
        
        job_duration_seconds.labels(job_type=job_type).observe(duration)
        
        self.logger.info(
            f"Job {status}",
            extra={
                "job_type": job_type,
                "job_id": job_id,
                "duration": duration,
                "event": status,
            }
        )
    
    def record_analysis_request(self, status: str, corridor_type: str = "unknown"):
        """Record analysis request metrics."""
        analysis_requests_total.labels(status=status, corridor_type=corridor_type).inc()
    
    def record_braess_detection(self, risk_level: str):
        """Record Braess paradox detection."""
        braess_paradox_detected_total.labels(risk_level=risk_level).inc()


class PhysicsMetrics:
    """Physics engine metrics collector."""
    
    def __init__(self):
        self.logger = logging.getLogger("app.metrics.physics")
    
    def record_request(self, method: str, duration: float, success: bool = True):
        """Record physics engine request metrics."""
        status = "success" if success else "error"
        
        physics_requests_total.labels(method=method, status=status).inc()
        physics_request_duration_seconds.labels(method=method).observe(duration)
        
        if duration > 30.0:
            self.logger.warning(
                f"Slow physics request detected",
                extra={
                    "method": method,
                    "duration": duration,
                    "status": status,
                }
            )


class CacheMetrics:
    """Cache metrics collector."""
    
    def __init__(self):
        self.logger = logging.getLogger("app.metrics.cache")
    
    def record_operation(self, operation: str, cache_name: str, success: bool = True):
        """Record cache operation metrics."""
        status = "hit" if success else "miss"
        cache_operations_total.labels(operation=operation, cache=cache_name, status=status).inc()
    
    def update_cache_size(self, cache_name: str, size_bytes: int):
        """Update cache size."""
        cache_size_bytes.labels(cache_name=cache_name).set(size_bytes)


class ErrorMetrics:
    """Error metrics collector."""
    
    def __init__(self):
        self.logger = logging.getLogger("app.metrics.errors")
    
    def record_error(self, error_type: str, component: str, error_message: str = ""):
        """Record error occurrence."""
        errors_total.labels(error_type=error_type, component=component).inc()
        
        self.logger.error(
            f"Error recorded",
            extra={
                "error_type": error_type,
                "component": component,
                "error_message": error_message,
            }
        )


def get_metrics_registry() -> CollectorRegistry:
    """Get the metrics registry."""
    return METRICS_REGISTRY


def generate_metrics() -> str:
    """Generate metrics in Prometheus format."""
    try:
        return generate_latest(METRICS_REGISTRY)
    except Exception as e:
        logger.error(f"Failed to generate metrics: {e}")
        return ""


def get_request_id() -> Optional[str]:
    """Get current request ID from context."""
    return request_id_var.get()


def set_request_id(request_id: str) -> None:
    """Set request ID in context."""
    request_id_var.set(request_id)


# Global metrics instances
database_metrics = DatabaseMetrics()
job_metrics = JobMetrics()
physics_metrics = PhysicsMetrics()
cache_metrics = CacheMetrics()
error_metrics = ErrorMetrics()
