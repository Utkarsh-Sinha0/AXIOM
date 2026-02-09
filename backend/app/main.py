"""
AXIOM Urban V2.0 - FastAPI Application Entry Point

AI-augmented traffic corridor analysis platform.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.interfaces.api.v1.router import api_router
from app.infrastructure.database.session import init_db, close_db
from app.middleware.rate_limit import RateLimitMiddleware
from app.infrastructure.cache.redis import close_cache
from app.infrastructure.messaging.pubsub import close_pubsub
from app.core.logging import setup_logging, get_logger, RequestLoggingMiddleware
from app.core.metrics import MetricsMiddleware
from app.core.exceptions import register_exception_handlers

# Initialize logging before anything else
settings = get_settings()
setup_logging(
    log_level=settings.log_level,
    log_format=settings.log_format if not settings.debug else "console",
)

logger = get_logger(__name__)


def _warm_up_rag(app: FastAPI) -> None:
    """Warm up RAG retriever and embeddings to avoid first-request latency."""
    from app.rag import HybridRetriever

    retriever = HybridRetriever()
    retriever._load()
    app.state.rag_retriever = retriever
    app.state.rag_warmup_completed = True
    embeddings = getattr(retriever, "_embeddings", None)
    chunks = getattr(retriever, "_chunks", None)
    logger.info(
        "RAG warm-up completed",
        extra={
            "chunks_loaded": len(chunks) if chunks is not None else 0,
            "embeddings_loaded": int(embeddings.size) if embeddings is not None else 0,
        },
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup/shutdown events."""
    # Startup
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    
    # Initialize database connection pool
    if settings.db_init_on_startup:
        try:
            await init_db()
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    else:
        logger.info("Database init on startup disabled")

    app.state.rag_warmup_attempted = True
    app.state.rag_warmup_completed = False
    if settings.rag_warmup_on_startup and settings.rag_enabled:
        try:
            _warm_up_rag(app)
        except Exception:
            logger.exception("RAG warm-up failed; falling back to lazy initialization.")

    yield
    
    # Shutdown
    logger.info("Shutting down...")
    await close_db()
    await close_cache()
    await close_pubsub()
    logger.info("Connections closed")


def create_application() -> FastAPI:
    """Application factory pattern."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-augmented traffic corridor analysis platform. "
            "Uses Gemini 2.0 for intelligent orchestration of traffic physics analysis, "
            "Braess's paradox detection, and IRC-compliant geometric redesign."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
        # OpenAPI customization
        openapi_tags=[
            {
                "name": "analysis",
                "description": "Traffic corridor analysis operations - create, monitor, and retrieve results",
            },
            {
                "name": "results",
                "description": "Analysis results including compliance scores and recommendations",
            },
            {
                "name": "thoughts",
                "description": "Agent reasoning steps and decision transparency",
            },
            {
                "name": "health",
                "description": "System health and dependency status checks",
            },
            {
                "name": "websocket",
                "description": "Real-time progress updates via WebSocket",
            },
        ],
    )

    # Register custom exception handlers
    register_exception_handlers(application)

    # Request logging middleware (must be first)
    application.add_middleware(RequestLoggingMiddleware)
    application.add_middleware(MetricsMiddleware)

    # CORS middleware -- NEVER allow wildcard origins in production
    raw_cors = os.environ.get("CORS_ORIGINS", settings.cors_origins or "")
    if settings.debug and (not raw_cors or raw_cors.strip() == "*"):
        cors_origins = ["*"]
    else:
        cors_origins = [o.strip() for o in raw_cors.split(",") if o.strip() and o.strip() != "*"]
        if not cors_origins:
            cors_origins = ["https://axiom.example.com"]

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    # Rate limiting middleware (10 requests/minute per IP)
    # Note: Only enabled in production to avoid test interference
    if not settings.debug:
        application.add_middleware(
            RateLimitMiddleware,
            max_requests=10,
            window_sec=60,
        )

    # Include API router
    application.include_router(api_router, prefix="/api/v1")

    # Static file serving for reports (development)
    # In production, nginx serves these files
    reports_dir = Path(settings.reports_dir)
    try:
        reports_dir.mkdir(parents=True, exist_ok=True)
        application.mount(
            "/static/reports",
            StaticFiles(directory=str(reports_dir)),
            name="reports",
        )
        logger.info(f"Static reports mounted from {reports_dir}")
    except Exception as e:
        logger.warning(f"Could not mount reports directory: {e}")

    return application


# Create application instance
app = create_application()


@app.get("/")
async def root():
    """Root endpoint - redirect to docs."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/api/docs",
    }


@app.post("/api/v1/direct-test")
async def direct_test():
    """Direct test endpoint to bypass router (debug only)."""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")
    return {"message": "Direct test works", "job_id": "test-123"}
