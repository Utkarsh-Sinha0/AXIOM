"""
AXIOM Urban V3.0 - Domain Model Helpers

This package now contains only non-ORM, domain-level helpers used by services
and algorithms (e.g., road type enums and junction design libraries).

ORM models live in: app.infrastructure.database.models
"""

from app.models.junction_designs import (  # noqa: F401
    ComplianceLevel,
    DesignCapacity,
    DesignCategory,
    DesignLibrary,
    DesignMatch,
    DesignSource,
    GeometryType,
    IRCCompliance,
    JunctionDesign,
    LaneConfiguration,
    PedestrianFacility,
    SignalPhase,
)
from app.models.road_types import (  # noqa: F401
    LANE_CAPACITY,
    LANE_COUNTS,
    OSM_HIGHWAY_MAPPING,
    ROAD_TYPE_DESCRIPTIONS,
    ROAD_TYPE_DISPLAY_NAMES,
    SPEED_LIMITS,
    RoadType,
    get_osm_filter_tags,
    get_road_type_for_highway,
)

__all__ = [
    # Junction design library
    "ComplianceLevel",
    "DesignCapacity",
    "DesignCategory",
    "DesignLibrary",
    "DesignMatch",
    "DesignSource",
    "GeometryType",
    "IRCCompliance",
    "JunctionDesign",
    "LaneConfiguration",
    "PedestrianFacility",
    "SignalPhase",
    # Road type helpers
    "LANE_CAPACITY",
    "LANE_COUNTS",
    "OSM_HIGHWAY_MAPPING",
    "ROAD_TYPE_DESCRIPTIONS",
    "ROAD_TYPE_DISPLAY_NAMES",
    "SPEED_LIMITS",
    "RoadType",
    "get_osm_filter_tags",
    "get_road_type_for_highway",
]
