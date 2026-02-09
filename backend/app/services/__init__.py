"""
AXIOM Urban V3.0 - Services Compatibility Layer

This module re-exports services from the new Clean Architecture location.
Provides backward compatibility for imports like:
    from app.services.analysis_service import AnalysisService

The canonical location is: app.application.services

Note: Individual services should be imported from their specific modules:
    from app.services.analysis_service import AnalysisService
    from app.services.geocoding import ReverseGeocoder
"""

# This file intentionally does not import all services as a batch
# to avoid circular import issues and make imports explicit.

# For direct "from app.services import X" usage:
# Use the specific module import instead:
# from app.services.module_name import ClassName

__all__ = [
    # List the modules available for explicit import
    "analysis_service",
    "corridor_service",
    "geocoding",
    "graph_builder",
    "osm_parser",
    "junction_detector",
    "junction_matcher",
    "junction_ai",
    "metrics_formatter",
    "recommendation_formatter",
    "validation_model",
    "growth_projector",
    "indian_driving_rules",
    "pdf_generator",
    "report_storage",
    "svg_generator",
    "geometry",
    "websocket_manager",
    "document_service",
    "cache",
    "pubsub",
    "overpass_client",
]
