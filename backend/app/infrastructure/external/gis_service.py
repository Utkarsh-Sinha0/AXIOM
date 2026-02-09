import json
import logging
import math
from typing import List, Dict, Any, Optional, Tuple
from shapely.geometry import shape, Point, Polygon, LineString
from shapely.validation import make_valid

from app.domain.schemas import ContextFeature

logger = logging.getLogger(__name__)

class GISService:
    """
    Service for handling GIS data, map files, and spatial context extraction.
    """
    
    def __init__(self):
        pass

    def parse_geojson(self, file_content: str) -> Dict[str, Any]:
        """
        Parse and validate GeoJSON content.
        """
        try:
            data = json.loads(file_content)
            if "type" not in data or ("features" not in data and "geometry" not in data):
                raise ValueError("Invalid GeoJSON structure")
            return data
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode GeoJSON: {e}")
            raise ValueError(f"Invalid JSON format: {e}")

    def extract_features_within_radius(
        self, 
        center_lat: float, 
        center_lng: float, 
        radius_meters: float, 
        context_features: List[ContextFeature]
    ) -> List[ContextFeature]:
        """
        Filter a list of context features to find those within a specific radius.
        Uses Haversine approximation for fast distance check.
        """
        relevant_features = []
        center_point = Point(center_lng, center_lat)
        
        # Buffer in degrees (rough approx suitable for small scale filtering)
        # 1 degree lat ~= 111km. 1m ~= 1/111000 degrees.
        degree_buffer = radius_meters / 111000.0
        
        for feature in context_features:
            dist = self._haversine_distance(
                center_lat, center_lng, 
                feature.location_lat, feature.location_lng
            )
            
            if dist <= radius_meters:
                # Update distance attribute if needed
                feature.distance_meters = round(dist, 1)
                relevant_features.append(feature)
                
        return relevant_features

    def get_road_layer_from_geojson(self, geojson_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract LineStrings representing roads from a GeoJSON FeatureCollection.
        """
        roads = []
        features = geojson_data.get("features", [])
        
        for f in features:
            geom_type = f.get("geometry", {}).get("type")
            if geom_type in ["LineString", "MultiLineString"]:
                roads.append(f)
                
        return roads

    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate the great circle distance between two points on the earth (specified in decimal degrees)
        """
        # Convert decimal degrees to radians 
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

        # Haversine formula 
        dlon = lon2 - lon1 
        dlat = lat2 - lat1 
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a)) 
        r = 6371000 # Radius of earth in meters
        return c * r

        return c * r

    def filter_network_by_type(self, roads: List[Dict[str, Any]], selected_types: List[str]) -> List[Dict[str, Any]]:
        """
        Filters road segments based on selected hierarchy types.
        Mappings:
        - Highway: motorway, trunk, primary
        - Arterial: secondary, tertiary
        - Collector: residential (if acting as collector), unclassified
        - Local: residential, service
        """
        filtered_roads = []
        # Mapping UI types to OSM tags
        tag_map = {
            "Highway": ["motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"],
            "Arterial": ["secondary", "secondary_link", "tertiary", "tertiary_link"],
            "Collector": ["unclassified"],
            "Local": ["residential", "living_street", "service"]
        }
        
        allowed_tags = []
        for t in selected_types:
            allowed_tags.extend(tag_map.get(t, []))
            
        for road in roads:
            # Assume road properties are in 'properties' dict of GeoJSON feature
            highway_tag = road.get("properties", {}).get("highway", "")
            if highway_tag in allowed_tags:
                filtered_roads.append(road)
                
        return filtered_roads

    def detect_boundary_junctions(self, roads: List[Dict[str, Any]]) -> List[Tuple[float, float]]:
        """
        Identifies junctions where high-speed roads (Highways) intersect with
        lower-tier roads.  These are critical friction points where speed
        differentials create conflict.

        Algorithm:
        1.  Classify each road feature by tier (highway / arterial / local).
        2.  Extract endpoint and vertex coordinates, rounded to ~1 m precision.
        3.  Build a coordinate -> set[tier] mapping.
        4.  Return coordinates shared by at least two *different* tiers.
        """
        TIER_HIGHWAY = "highway"
        TIER_ARTERIAL = "arterial"
        TIER_LOCAL = "local"

        highway_tags = {
            "motorway", "motorway_link", "trunk", "trunk_link",
            "primary", "primary_link",
        }
        arterial_tags = {
            "secondary", "secondary_link", "tertiary", "tertiary_link",
        }

        def _classify(feature: Dict[str, Any]) -> Optional[str]:
            tag = (feature.get("properties") or {}).get("highway", "")
            if tag in highway_tags:
                return TIER_HIGHWAY
            if tag in arterial_tags:
                return TIER_ARTERIAL
            return TIER_LOCAL

        # Round to ~1 m precision (5 decimal places ≈ 1.1 m at equator).
        def _round_coord(lon: float, lat: float) -> Tuple[float, float]:
            return (round(lon, 5), round(lat, 5))

        coord_tiers: Dict[Tuple[float, float], set] = {}

        for road in roads:
            tier = _classify(road)
            geom = (road.get("geometry") or {})
            geom_type = geom.get("type", "")
            coords_raw = geom.get("coordinates", [])

            coord_lists: List[list] = []
            if geom_type == "LineString":
                coord_lists.append(coords_raw)
            elif geom_type == "MultiLineString":
                coord_lists.extend(coords_raw)

            for coord_list in coord_lists:
                if not coord_list:
                    continue
                # Use endpoints (first and last) + interior vertices
                for pt in coord_list:
                    if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                        key = _round_coord(float(pt[0]), float(pt[1]))
                        coord_tiers.setdefault(key, set()).add(tier)

        # Boundary junctions: coordinates touched by at least two different tiers
        junctions: List[Tuple[float, float]] = []
        for (lon, lat), tiers in coord_tiers.items():
            if len(tiers) >= 2:
                junctions.append((lat, lon))  # return as (lat, lon) for consistency

        return junctions

    def check_is_optimized(self, traffic_data: Any) -> bool:
        """
        Heuristic check: Is the current state already optimal (LOS A or B)?
        Returns True if V/C Ratio < 0.6
        """
        # Heuristic: Check if average V/C ratio in data is < 0.6
        try:
            if isinstance(traffic_data, dict):
                vc_ratio = traffic_data.get("avg_vc_ratio", 1.0)
                return vc_ratio < 0.6
        except Exception:
            pass
        return False
        
    def merge_custom_data(self, base_roads: List[Dict[str, Any]], custom_geojson: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Merges base network with custom user-uploaded GeoJSON data.
        Custom data takes precedence (appended to list).
        """
        merged = base_roads.copy()
        custom_features = custom_geojson.get("features", [])
        
        for f in custom_features:
            # Add a flag to indicate source
            f.setdefault("properties", {})["source"] = "custom_upload"
            merged.append(f)
            
        return merged
        
    def validate_custom_zone(self, geojson_data: Dict[str, Any]) -> bool:
        """
        Validates if the uploaded GeoJSON contains valid geometry for a zone/network.
        """
        try:
            if "features" not in geojson_data:
                return False
            
            for f in geojson_data["features"]:
                geom = shape(f["geometry"])
                if not geom.is_valid:
                    return False
            return True
        except Exception as e:
            logger.error(f"GeoJSON validation error: {e}")
            return False

# Global Instance
gis_service = GISService()
