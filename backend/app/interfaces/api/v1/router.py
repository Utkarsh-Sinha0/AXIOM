"""
AXIOM Urban V3.0 - API v1 Router

Combines all endpoint routers into a single API router.
"""

from fastapi import APIRouter

from app.interfaces.api.v1.endpoints import analysis, calibration, config, demo, documents, results, thoughts, health, websocket, baseline, optimization, reports, network, designs

api_router = APIRouter()

# Include endpoint routers
api_router.include_router(
    health.router,
    prefix="/health",
    tags=["health"],
)

api_router.include_router(
    config.router,
    prefix="/config",
    tags=["config"],
)

api_router.include_router(
    analysis.router,
    prefix="/analysis",
    tags=["analysis"],
)

api_router.include_router(
    calibration.router,
    prefix="/calibration",
    tags=["calibration"],
)

api_router.include_router(
    network.router,
    prefix="/network",
    tags=["network"],
)

api_router.include_router(
    designs.router,
    prefix="/designs",
    tags=["designs"],
)

api_router.include_router(
    baseline.router,
    prefix="/baseline",
    tags=["baseline"],
)

api_router.include_router(
    optimization.router,
    prefix="/optimization",
    tags=["optimization"],
)

api_router.include_router(
    reports.router,
    prefix="/reports",
    tags=["reports"],
)

api_router.include_router(
    documents.router,
    prefix="/documents",
    tags=["documents"],
)

api_router.include_router(
    results.router,
    prefix="/results",
    tags=["results"],
)

api_router.include_router(
    thoughts.router,
    prefix="/thoughts",
    tags=["thoughts"],
)

api_router.include_router(
    websocket.router,
    prefix="/ws",
    tags=["websocket"],
)

api_router.include_router(
    demo.router,
    prefix="/demo",
    tags=["demo"],
)
