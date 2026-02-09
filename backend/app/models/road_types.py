"""
AXIOM Urban V3.0 - Road Type Enumeration

Defines road classification types for filtering OSM queries.
"""

from enum import Enum
from typing import Optional


class RoadType(Enum):
    """
    Road classification types based on IRC (Indian Roads Congress) standards.
    
    Maps to OpenStreetMap highway tags for filtering.
    """
    
    # High-speed, limited access roads (motorway, trunk)
    HIGHWAY = "highway"
    
    # Major urban roads (primary, secondary)
    ARTERIAL = "arterial"
    
    # Minor through roads (tertiary)
    COLLECTOR = "collector"
    
    # Neighborhood roads (residential, living_street)
    LOCAL = "local"
    
    # All road types
    ALL = "all"
    
    @classmethod
    def from_osm_tag(cls, tag: str) -> Optional["RoadType"]:
        """
        Convert OSM highway tag to RoadType.
        
        Args:
            tag: OSM highway tag value
            
        Returns:
            Corresponding RoadType or None if not found
        """
        if not tag:
            return None
        return OSM_HIGHWAY_MAPPING.get(tag)
    
    @classmethod
    def from_highway_tag(cls, tag: str) -> "RoadType":
        """
        Convert OSM highway tag to RoadType (alias for from_osm_tag).
        
        Args:
            tag: OSM highway tag value
            
        Returns:
            Corresponding RoadType or LOCAL as default
        """
        result = cls.from_osm_tag(tag)
        return result if result else cls.LOCAL
    
    @staticmethod
    def get_osm_tags(road_type: "RoadType") -> list[str]:
        """
        Get corresponding OSM highway tags for this road type.
        
        Args:
            road_type: RoadType enum value
            
        Returns:
            List of highway tag values
        """
        if road_type == RoadType.HIGHWAY:
            return ["motorway", "motorway_link", "trunk", "trunk_link"]
        elif road_type == RoadType.ARTERIAL:
            return ["primary", "primary_link", "secondary", "secondary_link"]
        elif road_type == RoadType.COLLECTOR:
            return ["tertiary", "tertiary_link"]
        elif road_type == RoadType.LOCAL:
            return ["residential", "living_street", "unclassified", "service"]
        elif road_type == RoadType.ALL:
            # Return all mapped tags
            return list(OSM_HIGHWAY_MAPPING.keys())
        return []
    
    def get_highway_tags(self) -> list[str]:
        """Instance method version of get_osm_tags."""
        return RoadType.get_osm_tags(self)


# OSM highway tag to RoadType mapping
OSM_HIGHWAY_MAPPING: dict[str, RoadType] = {
    # Highway class
    "motorway": RoadType.HIGHWAY,
    "motorway_link": RoadType.HIGHWAY,
    "trunk": RoadType.HIGHWAY,
    "trunk_link": RoadType.HIGHWAY,
    # Arterial class
    "primary": RoadType.ARTERIAL,
    "primary_link": RoadType.ARTERIAL,
    "secondary": RoadType.ARTERIAL,
    "secondary_link": RoadType.ARTERIAL,
    # Collector class
    "tertiary": RoadType.COLLECTOR,
    "tertiary_link": RoadType.COLLECTOR,
    # Local class
    "residential": RoadType.LOCAL,
    "living_street": RoadType.LOCAL,
    "unclassified": RoadType.LOCAL,
    "service": RoadType.LOCAL,
}

# Display names for each road type
ROAD_TYPE_DISPLAY_NAMES: dict[RoadType, str] = {
    RoadType.HIGHWAY: "Highway",
    RoadType.ARTERIAL: "Arterial Road",
    RoadType.COLLECTOR: "Collector Road",
    RoadType.LOCAL: "Local Road",
    RoadType.ALL: "All Road Types",
}

# Descriptions for each road type
ROAD_TYPE_DESCRIPTIONS: dict[RoadType, str] = {
    RoadType.HIGHWAY: "High-speed, limited access roads including motorways and trunk roads",
    RoadType.ARTERIAL: "Major urban roads including primary and secondary roads",
    RoadType.COLLECTOR: "Minor through roads including tertiary roads",
    RoadType.LOCAL: "Neighborhood roads including residential and unclassified roads",
    RoadType.ALL: "All road types combined",
}

# IRC-based speed limits (km/h) by road type
SPEED_LIMITS = {
    RoadType.HIGHWAY: 100,
    RoadType.ARTERIAL: 60,
    RoadType.COLLECTOR: 40,
    RoadType.LOCAL: 30,
}

# Typical lane counts by road type
LANE_COUNTS = {
    RoadType.HIGHWAY: 4,
    RoadType.ARTERIAL: 4,
    RoadType.COLLECTOR: 2,
    RoadType.LOCAL: 2,
}

# Capacity per lane in vph (vehicles per hour)
LANE_CAPACITY = {
    RoadType.HIGHWAY: 2000,
    RoadType.ARTERIAL: 1200,
    RoadType.COLLECTOR: 800,
    RoadType.LOCAL: 400,
}


def get_road_type_for_highway(tag: str) -> Optional[RoadType]:
    """
    Convenience function to get road type for a highway tag.
    
    Args:
        tag: OSM highway tag
        
    Returns:
        RoadType or None
    """
    return RoadType.from_osm_tag(tag)


def get_osm_filter_tags(road_types: list[RoadType]) -> list[str]:
    """
    Get OSM filter tags for multiple road types.
    
    Args:
        road_types: List of RoadType values
        
    Returns:
        List of OSM highway tags (deduplicated)
    """
    if not road_types:
        return []
    
    tags = set()
    for rt in road_types:
        tags.update(RoadType.get_osm_tags(rt))
    
    return list(tags)


def road_types_for_environment(environment: str | None) -> list[RoadType] | None:
    """
    Map UI-level road environment selections to RoadType filters.

    Args:
        environment: "urban", "highway", "rural", "junction", or None

    Returns:
        List of RoadType values or None to use default highway types.
    """
    if not environment:
        return None

    env = str(environment).lower().strip()
    if env == "highway":
        return [RoadType.HIGHWAY]
    if env == "urban":
        return [RoadType.ARTERIAL, RoadType.COLLECTOR, RoadType.LOCAL]
    if env == "rural":
        return [RoadType.HIGHWAY, RoadType.ARTERIAL, RoadType.COLLECTOR]
    if env == "junction":
        return [RoadType.ALL]
    return None


def road_filter_key(road_types: list[RoadType] | None) -> str:
    """Create a stable cache key segment for road type filters."""
    if not road_types:
        return "default"
    tags = get_osm_filter_tags(road_types)
    if not tags:
        return "default"
    return "-".join(sorted(tags))
