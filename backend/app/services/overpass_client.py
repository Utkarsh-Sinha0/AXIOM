"""
AXIOM Urban V3.0 - Overpass API Client

Fetches road network data from OpenStreetMap via Overpass API.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

# Default highway types to query
HIGHWAY_TYPES = [
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
]


class OverpassError(Exception):
    """Error during Overpass API request."""
    pass


@dataclass
class OverpassConfig:
    """Configuration for Overpass API client."""
    base_url: str = "https://overpass-api.de/api/interpreter"
    timeout_sec: float = 30.0
    max_retries: int = 2
    retry_delay_sec: float = 2.0


class OverpassClient:
    """
    Client for fetching road network data from OpenStreetMap via Overpass API.
    
    Supports filtering by road types and includes traffic signals and institutions.
    """
    
    def __init__(self, config: Optional[OverpassConfig] = None):
        """
        Initialize the Overpass client.
        
        Args:
            config: Optional configuration override
        """
        self.config = config or OverpassConfig()
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self) -> "OverpassClient":
        """Async context manager entry."""
        self._client = httpx.AsyncClient(timeout=self.config.timeout_sec)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()
    
    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    def _build_highway_query(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        road_types: Optional[list] = None,
    ) -> str:
        """
        Build Overpass QL query for highway data.
        
        Args:
            lat: Center latitude
            lon: Center longitude
            radius_m: Search radius in meters
            road_types: Optional list of RoadType enums to filter
            
        Returns:
            Overpass QL query string
        """
        # Determine highway tags to query
        if road_types is None or len(road_types) == 0:
            highway_tags = HIGHWAY_TYPES
        else:
            highway_tags = set()
            for rt in road_types:
                rt_value = rt.value if hasattr(rt, 'value') else str(rt)
                if rt_value == "highway":
                    highway_tags.update(["motorway", "motorway_link", "trunk", "trunk_link"])
                elif rt_value == "arterial":
                    highway_tags.update(["primary", "primary_link", "secondary", "secondary_link"])
                elif rt_value == "collector":
                    highway_tags.update(["tertiary", "tertiary_link"])
                elif rt_value == "local":
                    highway_tags.update(["residential", "living_street", "unclassified"])
                elif rt_value == "all":
                    highway_tags.update(HIGHWAY_TYPES + ["residential", "living_street", "unclassified"])
            highway_tags = list(highway_tags)
        
        # Build highway filter
        highway_filter = "|".join(highway_tags)
        
        query = f"""
[out:json][timeout:{int(self.config.timeout_sec)}];
(
  // Roads
  way["highway"~"^({highway_filter})$"](around:{radius_m},{lat},{lon});
  // Traffic signals
  node["highway"="traffic_signals"](around:{radius_m},{lat},{lon});
  // Institutions
  node["amenity"~"school|hospital|college|university"](around:{radius_m},{lat},{lon});
  way["amenity"~"school|hospital|college|university"](around:{radius_m},{lat},{lon});
);
out body;
>;
out skel qt;
"""
        return query
    
    async def fetch_highways(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        road_types: Optional[list] = None,
    ) -> dict[str, Any]:
        """
        Fetch highway data from Overpass API.
        
        Args:
            lat: Center latitude (-90 to 90)
            lon: Center longitude (-180 to 180)
            radius_m: Search radius in meters (50 to 1500)
            road_types: Optional list of RoadType enums
            
        Returns:
            Dict with 'elements' key containing OSM data
            
        Raises:
            ValueError: If coordinates or radius are invalid
            OverpassError: If API request fails
        """
        # Validate inputs
        if not -90 <= lat <= 90:
            raise ValueError(f"Invalid latitude: {lat}. Must be between -90 and 90.")
        if not -180 <= lon <= 180:
            raise ValueError(f"Invalid longitude: {lon}. Must be between -180 and 180.")
        if not 50 <= radius_m <= 1500:
            raise ValueError(f"Radius must be between 50 and 1500 meters, got {radius_m}")
        
        query = self._build_highway_query(lat, lon, radius_m, road_types)
        
        # Ensure client is available
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.config.timeout_sec)
        
        # Retry logic
        last_error = None
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await self._client.post(
                    self.config.base_url,
                    data={"data": query},
                )
                
                if response.status_code == 200:
                    data = response.json()
                    if "elements" not in data:
                        raise OverpassError("Invalid response: missing 'elements' key")
                    return data
                elif response.status_code == 400:
                    raise OverpassError(f"Invalid query: {response.text}")
                elif response.status_code == 429:
                    logger.warning(f"Rate limited, retrying in {self.config.retry_delay_sec}s...")
                    await asyncio.sleep(self.config.retry_delay_sec)
                    continue
                else:
                    raise OverpassError(f"HTTP {response.status_code}: {response.text}")
                    
            except httpx.TimeoutException as e:
                last_error = e
                logger.warning(f"Timeout on attempt {attempt + 1}")
            except OverpassError:
                raise
            except Exception as e:
                last_error = e
                logger.warning(f"Error on attempt {attempt + 1}: {e}")
        
        raise OverpassError(f"Failed after {self.config.max_retries + 1} attempts: {last_error}")


class OverpassQueryBuilder:
    """Helper class for building complex Overpass queries."""
    
    def __init__(self):
        self.parts = []
    
    def add_way_filter(self, key: str, value: str) -> "OverpassQueryBuilder":
        """Add a way filter."""
        self.parts.append(f'way["{key}"="{value}"]')
        return self
    
    def add_node_filter(self, key: str, value: str) -> "OverpassQueryBuilder":
        """Add a node filter."""
        self.parts.append(f'node["{key}"="{value}"]')
        return self
    
    def build(self, timeout: int = 30) -> str:
        """Build the complete query."""
        filters = ";\n".join(self.parts)
        return f"[out:json][timeout:{timeout}];\n(\n{filters}\n);\nout body;\n>;\nout skel qt;"
