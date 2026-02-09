"""
AXIOM Urban V2.0 - OSM Response Parser

Parses OpenStreetMap Overpass API JSON responses into structured Python objects
for road network analysis.
"""

import logging
import math
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


# POI tag families that generate recurring traffic demand
AMENITY_POIS = {
    "school",
    "hospital",
    "college",
    "university",
    "clinic",
    "kindergarten",
    "bus_station",
    "taxi",
    "parking",
    "parking_entrance",
    "marketplace",
    "townhall",
    "courthouse",
    "police",
    "fire_station",
    "post_office",
    "bank",
    "atm",
    "fuel",
    "restaurant",
    "fast_food",
    "cafe",
    "place_of_worship",
    "community_centre",
    "library",
}

SHOP_POIS = {
    "mall",
    "supermarket",
    "department_store",
    "convenience",
    "wholesale",
}

LEISURE_POIS = {
    "park",
    "playground",
    "stadium",
    "sports_centre",
    "recreation_ground",
}

TOURISM_POIS = {
    "hotel",
    "guest_house",
    "hostel",
    "attraction",
    "museum",
}

PUBLIC_TRANSPORT_POIS = {
    "station",
    "stop_position",
    "platform",
}

RAILWAY_POIS = {
    "station",
    "tram_stop",
    "halt",
}


@dataclass
class OSMNode:
    """Represents an OpenStreetMap node."""
    
    id: int
    lat: float
    lon: float
    tags: dict[str, str] = field(default_factory=dict)
    
    @property
    def is_traffic_signal(self) -> bool:
        """Check if this node is a traffic signal."""
        return self.tags.get("highway") == "traffic_signals"
    
    @property
    def is_institution(self) -> bool:
        """Check if this node is a traffic-generating POI."""
        return self.poi_type is not None
    
    @property
    def institution_type(self) -> str | None:
        """Backward-compatible alias for POI type."""
        return self.poi_type
    
    @property
    def institution_name(self) -> str | None:
        """Get institution name if applicable."""
        if self.is_institution:
            return self.tags.get("name")
        return None

    @property
    def poi_category(self) -> str | None:
        """Return the tag family that classifies this POI."""
        if "amenity" in self.tags and self.tags.get("amenity") in AMENITY_POIS:
            return "amenity"
        if "shop" in self.tags and self.tags.get("shop") in SHOP_POIS:
            return "shop"
        if "leisure" in self.tags and self.tags.get("leisure") in LEISURE_POIS:
            return "leisure"
        if "tourism" in self.tags and self.tags.get("tourism") in TOURISM_POIS:
            return "tourism"
        if "public_transport" in self.tags and self.tags.get("public_transport") in PUBLIC_TRANSPORT_POIS:
            return "public_transport"
        if "railway" in self.tags and self.tags.get("railway") in RAILWAY_POIS:
            return "railway"
        return None

    @property
    def poi_type(self) -> str | None:
        """Return the specific POI type value."""
        category = self.poi_category
        if not category:
            return None
        return self.tags.get(category)


@dataclass
class OSMWay:
    """Represents an OpenStreetMap way (road segment)."""
    
    id: int
    node_refs: list[int]
    tags: dict[str, str] = field(default_factory=dict)
    
    @property
    def highway_type(self) -> str | None:
        """Get the highway type (primary, secondary, etc.)."""
        return self.tags.get("highway")
    
    @property
    def is_highway(self) -> bool:
        """Check if this way is a highway."""
        return self.highway_type is not None
    
    @property
    def is_oneway(self) -> bool:
        """Check if this is a one-way road."""
        oneway = self.tags.get("oneway", "no").lower()
        return oneway in {"yes", "true", "1"}
    
    @property
    def lane_count(self) -> int:
        """Get number of lanes (default 2 for two-way, 1 for one-way)."""
        lanes = self.tags.get("lanes")
        if lanes:
            try:
                return int(lanes)
            except ValueError:
                pass
        return 1 if self.is_oneway else 2
    
    @property
    def max_speed(self) -> int | None:
        """Get max speed in km/h if specified."""
        maxspeed = self.tags.get("maxspeed")
        if maxspeed:
            try:
                # Handle "50 mph" format
                if "mph" in maxspeed:
                    return int(float(maxspeed.replace("mph", "").strip()) * 1.60934)
                return int(maxspeed)
            except ValueError:
                pass
        return None
    
    @property
    def name(self) -> str | None:
        """Get road name."""
        return self.tags.get("name")
    
    @property
    def is_institution(self) -> bool:
        """Check if this way represents a traffic-generating POI."""
        return self.poi_type is not None

    @property
    def poi_category(self) -> str | None:
        if "amenity" in self.tags and self.tags.get("amenity") in AMENITY_POIS:
            return "amenity"
        if "shop" in self.tags and self.tags.get("shop") in SHOP_POIS:
            return "shop"
        if "leisure" in self.tags and self.tags.get("leisure") in LEISURE_POIS:
            return "leisure"
        if "tourism" in self.tags and self.tags.get("tourism") in TOURISM_POIS:
            return "tourism"
        if "public_transport" in self.tags and self.tags.get("public_transport") in PUBLIC_TRANSPORT_POIS:
            return "public_transport"
        if "railway" in self.tags and self.tags.get("railway") in RAILWAY_POIS:
            return "railway"
        return None

    @property
    def poi_type(self) -> str | None:
        category = self.poi_category
        if not category:
            return None
        return self.tags.get(category)


@dataclass
class Institution:
    """Represents a detected institution near the road network."""
    
    osm_id: int
    lat: float
    lon: float
    institution_type: str
    name: str | None
    category: str | None = None
    
    def distance_to(self, lat: float, lon: float) -> float:
        """Calculate distance to a point in meters using Haversine formula."""
        return haversine_distance(self.lat, self.lon, lat, lon)


@dataclass
class ParsedOSMData:
    """Container for parsed OSM data."""
    
    nodes: dict[int, OSMNode]
    ways: list[OSMWay]
    institutions: list[Institution]
    traffic_signals: list[OSMNode]
    
    @property
    def node_count(self) -> int:
        return len(self.nodes)
    
    @property
    def way_count(self) -> int:
        return len(self.ways)
    
    @property
    def highway_ways(self) -> list[OSMWay]:
        """Get only highway ways."""
        return [w for w in self.ways if w.is_highway]


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance between two points in meters.
    
    Uses the Haversine formula.
    """
    R = 6371000  # Earth's radius in meters
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = (
        math.sin(delta_phi / 2) ** 2 +
        math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


class OSMParser:
    """
    Parser for OpenStreetMap Overpass API responses.
    
    Extracts nodes, ways, traffic signals, and institutions from
    the JSON response.
    
    Usage:
        parser = OSMParser()
        data = parser.parse(overpass_response)
        
        # Access parsed data
        for node_id, node in data.nodes.items():
            print(node.lat, node.lon)
    """
    
    def parse(self, response: dict[str, Any]) -> ParsedOSMData:
        """
        Parse Overpass API JSON response.
        
        Args:
            response: JSON response from Overpass API
        
        Returns:
            ParsedOSMData containing nodes, ways, and institutions
        """
        elements = response.get("elements", [])
        
        nodes: dict[int, OSMNode] = {}
        ways: list[OSMWay] = []
        institutions: list[Institution] = []
        traffic_signals: list[OSMNode] = []
        
        # First pass: parse all elements
        for element in elements:
            element_type = element.get("type")
            
            if element_type == "node":
                node = self._parse_node(element)
                nodes[node.id] = node
                
                # Track special nodes
                if node.is_traffic_signal:
                    traffic_signals.append(node)
                if node.is_institution:
                    institutions.append(Institution(
                        osm_id=node.id,
                        lat=node.lat,
                        lon=node.lon,
                        institution_type=node.institution_type or "",
                        name=node.institution_name,
                        category=node.poi_category,
                    ))
            
            elif element_type == "way":
                way = self._parse_way(element)
                ways.append(way)
                
                # Handle institution ways (buildings)
                if way.is_institution:
                    # Use first node as location (centroid would be better)
                    if way.node_refs:
                        first_node_id = way.node_refs[0]
                        # We'll resolve coordinates later when we have all nodes
        
        # Second pass: resolve institution way coordinates
        for way in ways:
            if way.is_institution and way.node_refs:
                # Calculate centroid from node coordinates
                coords = []
                for node_id in way.node_refs:
                    if node_id in nodes:
                        node = nodes[node_id]
                        coords.append((node.lat, node.lon))
                
                if coords:
                    avg_lat = sum(c[0] for c in coords) / len(coords)
                    avg_lon = sum(c[1] for c in coords) / len(coords)
                    institutions.append(Institution(
                        osm_id=way.id,
                        lat=avg_lat,
                        lon=avg_lon,
                        institution_type=way.poi_type or "",
                        name=way.tags.get("name"),
                        category=way.poi_category,
                    ))
        
        logger.info(
            "Parsed OSM response",
            extra={
                "nodes": len(nodes),
                "ways": len(ways),
                "institutions": len(institutions),
                "traffic_signals": len(traffic_signals),
            },
        )
        
        return ParsedOSMData(
            nodes=nodes,
            ways=ways,
            institutions=institutions,
            traffic_signals=traffic_signals,
        )
    
    def _parse_node(self, element: dict[str, Any]) -> OSMNode:
        """Parse a node element."""
        return OSMNode(
            id=element["id"],
            lat=element["lat"],
            lon=element["lon"],
            tags=element.get("tags", {}),
        )
    
    def _parse_way(self, element: dict[str, Any]) -> OSMWay:
        """Parse a way element."""
        return OSMWay(
            id=element["id"],
            node_refs=element.get("nodes", []),
            tags=element.get("tags", {}),
        )
    
    def find_institutions_near_junction(
        self,
        data: ParsedOSMData,
        lat: float,
        lon: float,
        max_distance_m: float = 200.0,
    ) -> list[dict[str, Any]]:
        """
        Find institutions within a distance of a junction.
        
        Args:
            data: Parsed OSM data
            lat: Junction latitude
            lon: Junction longitude
            max_distance_m: Maximum distance in meters (default 200m)
        
        Returns:
            List of nearby institutions with distance
        """
        nearby = []
        
        for inst in data.institutions:
            distance = inst.distance_to(lat, lon)
            
            if distance <= max_distance_m:
                nearby.append({
                    "osm_id": inst.osm_id,
                    "type": inst.institution_type,
                    "name": inst.name,
                    "distance_m": round(distance, 1),
                    "lat": inst.lat,
                    "lon": inst.lon,
                    "category": inst.category,
                })
        
        # Sort by distance
        nearby.sort(key=lambda x: x["distance_m"])
        
        return nearby
    
    def associate_institutions_with_junctions(
        self,
        data: ParsedOSMData,
        junction_coords: list[tuple[int, float, float]],
        max_distance_m: float = 200.0,
    ) -> dict[int, list[dict[str, Any]]]:
        """
        Associate institutions with nearby junctions.
        
        Args:
            data: Parsed OSM data
            junction_coords: List of (junction_id, lat, lon) tuples
            max_distance_m: Maximum distance in meters
        
        Returns:
            Dict mapping junction_id to list of nearby institutions
        """
        result: dict[int, list[dict[str, Any]]] = {}
        
        for junction_id, lat, lon in junction_coords:
            nearby = self.find_institutions_near_junction(
                data, lat, lon, max_distance_m
            )
            if nearby:
                result[junction_id] = nearby
        
        return result
