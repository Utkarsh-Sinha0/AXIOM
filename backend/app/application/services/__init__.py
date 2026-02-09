# Business Logic Services

from app.application.services.analysis_service import AnalysisService
from app.infrastructure.cache.redis import CacheService, get_cache, close_cache
from app.application.services.corridor_service import CorridorService
from app.application.services.graph_builder import GraphBuilder
from app.application.services.osm_parser import OSMParser, ParsedOSMData
from app.infrastructure.external.osm_client import OSMClient, OverpassError
from app.application.services.svg_generator import SVGGenerator, Style, Point, RoadStyles
from app.infrastructure.messaging.pubsub import PubSubService, get_pubsub, close_pubsub
from app.application.services.websocket_manager import WebSocketManager, get_websocket_manager

# Geometry generators
from app.application.services.geometry import (
    DDIGenerator,
    TurboRoundaboutGenerator,
    SignalDiagramGenerator,
)

# Compliance checkers
from app.application.services.compliance import (
    IRC106Checker,
    IRC106Rule,
    IRC119Checker,
    IRC119Rule,
    ComplianceScorer,
    CheckResult,
    ComplianceReport,
    ViolationSeverity,
)

__all__ = [
    # Analysis
    "AnalysisService",
    # Cache
    "CacheService",
    "get_cache",
    "close_cache",
    # Pub/Sub
    "PubSubService",
    "get_pubsub",
    "close_pubsub",
    # WebSocket
    "WebSocketManager",
    "get_websocket_manager",
    # OSM
    "OSMClient",
    "OverpassError",
    "OSMParser",
    "ParsedOSMData",
    # Graph
    "GraphBuilder",
    # Corridor
    "CorridorService",
    # SVG Generator
    "SVGGenerator",
    "Style",
    "Point",
    "RoadStyles",
    # Geometry Generators
    "DDIGenerator",
    "TurboRoundaboutGenerator",
    "SignalDiagramGenerator",
    # Compliance
    "IRC106Checker",
    "IRC106Rule",
    "IRC119Checker",
    "IRC119Rule",
    "ComplianceScorer",
    "CheckResult",
    "ComplianceReport",
    "ViolationSeverity",
]
