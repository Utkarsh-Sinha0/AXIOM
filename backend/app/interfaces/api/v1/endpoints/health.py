"""
AXIOM Urban V3.0 - Health Check Endpoint
Sprint 7: DevOps & Production Deployment - S7-T7

Provides comprehensive health status for load balancers and monitoring
including metrics, readiness, and liveness probes.
"""

import asyncio
import os
import psutil
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.infrastructure.database.session import get_db
from app.core.logging import get_logger
from app.infrastructure.cache.redis import CacheService, get_cache
from app.core.metrics import generate_metrics, get_metrics_registry

logger = get_logger(__name__)
router = APIRouter(tags=["health"])
settings = get_settings()


class HealthResponse(BaseModel):
    """Comprehensive health check response model."""
    status: str
    timestamp: str
    version: str
    environment: str
    uptime_seconds: float
    checks: Dict[str, Any]
    metrics: Optional[Dict[str, Any]] = None


class CheckResult(BaseModel):
    """Individual health check result."""
    status: str
    response_time_ms: Optional[float] = None
    error: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class SystemMetrics(BaseModel):
    """System resource metrics."""
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_available_mb: float
    disk_percent: float
    disk_used_gb: float
    disk_available_gb: float
    load_average: Optional[float] = None


# Application startup time
STARTUP_TIME = time.time()


async def check_database(db: AsyncSession) -> CheckResult:
    """Check PostgreSQL connection with timing."""
    start_time = time.time()
    try:
        result = await db.execute(text("SELECT 1 as health_check"))
        if result.scalar() == 1:
            response_time = (time.time() - start_time) * 1000
            
            # Get additional database stats
            try:
                stats_result = await db.execute(text("""
                    SELECT 
                        count(*) as total_connections,
                        count(*) FILTER (WHERE state = 'active') as active_connections
                    FROM pg_stat_activity
                """))
                stats = stats_result.first()
                
                return CheckResult(
                    status="connected",
                    response_time_ms=response_time,
                    details={
                        "total_connections": stats.total_connections,
                        "active_connections": stats.active_connections
                    }
                )
            except Exception:
                return CheckResult(
                    status="connected",
                    response_time_ms=response_time
                )
        else:
            return CheckResult(
                status="error",
                response_time_ms=(time.time() - start_time) * 1000,
                error="Unexpected result from database"
            )
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return CheckResult(
            status="disconnected",
            response_time_ms=(time.time() - start_time) * 1000,
            error=str(e)
        )


async def check_redis() -> CheckResult:
    """Check Redis connection with timing."""
    start_time = time.time()
    try:
        cache = await get_cache()
        healthy = await cache.health_check()
        response_time = (time.time() - start_time) * 1000
        
        if healthy:
            # Get Redis info
            try:
                info = await cache.get_info()
                return CheckResult(
                    status="connected",
                    response_time_ms=response_time,
                    details={
                        "redis_version": info.get("redis_version"),
                        "used_memory": info.get("used_memory_human"),
                        "connected_clients": info.get("connected_clients")
                    }
                )
            except Exception:
                return CheckResult(
                    status="connected",
                    response_time_ms=response_time
                )
        else:
            return CheckResult(
                status="disconnected",
                response_time_ms=response_time,
                error="Redis ping failed"
            )
    except Exception as e:
        logger.warning(f"Redis health check failed: {e}")
        return CheckResult(
            status="disconnected",
            response_time_ms=(time.time() - start_time) * 1000,
            error=str(e)
        )


async def check_physics_engine() -> CheckResult:
    """Check Physics gRPC service availability."""
    start_time = time.time()
    try:
        # Import here to avoid circular imports
        from app.infrastructure.external.physics_client import get_physics_client, PhysicsClient as GrpcPhysicsClient

        client = get_physics_client()
        if not isinstance(client, GrpcPhysicsClient):
            raise RuntimeError("Physics gRPC client not configured")

        grpc_health = await client.check_health(service="", timeout=2.0)
        sumo_health = await client.check_health(service="sumo", timeout=2.0)

        response_time = (time.time() - start_time) * 1000
        details = {
            "grpc_address": settings.physics_grpc_url,
            "grpc_health": grpc_health,
            "sumo": "available" if bool(sumo_health.get("ok")) else "unavailable",
            "sumo_health": sumo_health,
        }

        base_ok = bool(grpc_health.get("ok"))
        ok = base_ok
        if settings.engine_strict_mode and settings.sumo_enabled:
            ok = ok and bool(sumo_health.get("ok"))

        error = None
        if not ok:
            if not base_ok:
                error = str(grpc_health.get("error") or "Physics health check failed")
            elif settings.engine_strict_mode and settings.sumo_enabled:
                error = str(sumo_health.get("error") or f"SUMO not serving (status={sumo_health.get('status')})")

        return CheckResult(
            status="available" if ok else "unavailable",
            response_time_ms=response_time,
            error=error,
            details=details,
        )
    except Exception as e:
        logger.warning(f"Physics engine health check failed: {e}")
        return CheckResult(
            status="unavailable",
            response_time_ms=(time.time() - start_time) * 1000,
            error=str(e)
        )


def get_system_metrics() -> SystemMetrics:
    """Get system resource metrics."""
    # CPU metrics
    cpu_percent = psutil.cpu_percent(interval=0.1)
    
    # Memory metrics
    memory = psutil.virtual_memory()
    memory_used_mb = memory.used / (1024 * 1024)
    memory_available_mb = memory.available / (1024 * 1024)
    
    # Disk metrics
    disk = psutil.disk_usage('/')
    disk_used_gb = disk.used / (1024 * 1024 * 1024)
    disk_available_gb = disk.available / (1024 * 1024 * 1024)
    
    # Load average (Unix only)
    load_avg = None
    try:
        load_avg = psutil.getloadavg()[0] if hasattr(psutil, 'getloadavg') else None
    except (AttributeError, OSError):
        pass
    
    return SystemMetrics(
        cpu_percent=cpu_percent,
        memory_percent=memory.percent,
        memory_used_mb=memory_used_mb,
        memory_available_mb=memory_available_mb,
        disk_percent=disk.percent,
        disk_used_gb=disk_used_gb,
        disk_available_gb=disk_available_gb,
        load_average=load_avg
    )


@router.get(
    "",
    response_model=HealthResponse,
    summary="Comprehensive system health check",
    description="""
    Check the health of all system dependencies with detailed metrics.
    
    **Checks performed:**
    - PostgreSQL database connectivity and stats
    - Redis cache connectivity and info
    - Physics gRPC service availability
    - System resource utilization
    
    **Usage:**
    - Load balancers should use this for health checks
    - Returns 200 if all critical dependencies are healthy
    - Returns 503 if any critical dependency is unhealthy
    """,
    responses={
        200: {
            "description": "All dependencies healthy",
            "content": {
                "application/json": {
                    "example": {
                        "status": "healthy",
                        "timestamp": "2024-01-15T10:30:00Z",
                        "version": "3.0.0",
                        "environment": "production",
                        "uptime_seconds": 3600.0,
                        "checks": {
                            "database": {"status": "connected"},
                            "redis": {"status": "connected"},
                            "physics_engine": {"status": "available"}
                        }
                    }
                }
            }
        },
        503: {
            "description": "One or more dependencies unhealthy"
        }
    }
)
async def health_check(
    db: AsyncSession = Depends(get_db),
    include_metrics: bool = False,
):
    """
    Comprehensive health check with detailed metrics.
    """
    # Run all checks concurrently
    db_check, redis_check, physics_check = await asyncio.gather(
        check_database(db),
        check_redis(),
        check_physics_engine(),
        return_exceptions=True
    )
    
    # Handle exceptions
    if isinstance(db_check, Exception):
        db_check = CheckResult(status="error", error=str(db_check))
    if isinstance(redis_check, Exception):
        redis_check = CheckResult(status="error", error=str(redis_check))
    if isinstance(physics_check, Exception):
        physics_check = CheckResult(status="error", error=str(physics_check))
    
    # Determine overall health – only the database is critical.
    # Redis is a cache/pub-sub layer; the app degrades gracefully without it,
    # so a Redis Cloud blip should NOT cause Docker to restart the container.
    critical_checks = [
        db_check.status == "connected",
        redis_check.status == "connected",
        physics_check.status == "available",
    ]
    all_healthy = all(critical_checks)
    
    # Build response
    checks = {
        "database": db_check.dict(),
        "redis": redis_check.dict(),
        "physics_engine": physics_check.dict()
    }
    
    # Add system metrics if requested
    metrics_data = None
    if include_metrics:
        system_metrics = get_system_metrics()
        metrics_data = system_metrics.dict()
    
    response_data = {
        "status": "healthy" if all_healthy else "unhealthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": settings.app_version,
        "environment": os.environ.get("ENVIRONMENT", "development"),
        "uptime_seconds": time.time() - STARTUP_TIME,
        "checks": checks,
        "metrics": metrics_data
    }
    
    if all_healthy:
        return response_data
    else:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=response_data,
        )


@router.get("/ready")
async def readiness_check(
    db: AsyncSession = Depends(get_db),
):
    """
    Kubernetes readiness probe endpoint.
    
    Returns 200 only if the application is ready to receive traffic.
    Checks database connectivity as the critical dependency.
    """
    db_check = await check_database(db)
    
    if db_check.status == "connected":
        return {
            "status": "ready",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "checks": {"database": db_check.dict()}
        }
    else:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not ready",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "reason": "database unavailable",
                "checks": {"database": db_check.dict()}
            },
        )


@router.get("/live")
async def liveness_check():
    """
    Kubernetes liveness probe endpoint.
    
    Returns 200 if the application process is running.
    This check is intentionally simple - just confirms the server responds.
    """
    uptime = time.time() - STARTUP_TIME
    return {
        "status": "alive",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": uptime
    }


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics_endpoint():
    """
    Prometheus metrics endpoint.
    
    Returns application metrics in Prometheus format.
    """
    try:
        metrics_data = generate_metrics()
        return PlainTextResponse(
            content=metrics_data,
            media_type="text/plain; version=0.0.4; charset=utf-8"
        )
    except Exception as e:
        logger.error(f"Failed to generate metrics: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Failed to generate metrics"}
        )


@router.get("/info")
async def info_endpoint():
    """
    Application information endpoint.
    
    Returns basic application information for monitoring.
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "environment": os.environ.get("ENVIRONMENT", "development"),
        "python_version": f"{psutil.sys.version_info.major}.{psutil.sys.version_info.minor}.{psutil.sys.version_info.micro}",
        "startup_time": datetime.fromtimestamp(STARTUP_TIME, timezone.utc).isoformat(),
        "uptime_seconds": time.time() - STARTUP_TIME
    }
