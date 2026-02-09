"""
AXIOM Urban V3.0 - Overpass API Client

Async HTTP client for fetching road network data from OpenStreetMap Overpass API.
Supports filtering by road type (Highway, Arterial, Collector, Local).
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.models.road_types import RoadType, get_osm_filter_tags

logger = logging.getLogger(__name__)

# Default Overpass API endpoint
DEFAULT_OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Fallback Overpass API endpoints (used if primary is down/slow)
OVERPASS_ENDPOINTS = [
    DEFAULT_OVERPASS_URL,
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.nchc.org.tw/api/interpreter",
    "https://overpass.openstreetmap.fr/api/interpreter",
]

# Highway types to fetch (in order of importance)
HIGHWAY_TYPES = [
    "primary",
    "secondary",
    "tertiary",
    "primary_link",
    "secondary_link",
    "tertiary_link",
    "trunk",
    "trunk_link",
]

# Amenity + POI tags that typically generate traffic (schools, malls, transit, etc.)
AMENITY_POIS = [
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
]

SHOP_POIS = [
    "mall",
    "supermarket",
    "department_store",
    "convenience",
    "wholesale",
]

LEISURE_POIS = [
    "park",
    "playground",
    "stadium",
    "sports_centre",
    "recreation_ground",
]

TOURISM_POIS = [
    "hotel",
    "guest_house",
    "hostel",
    "attraction",
    "museum",
]

PUBLIC_TRANSPORT_POIS = [
    "station",
    "stop_position",
    "platform",
]

RAILWAY_POIS = [
    "station",
    "tram_stop",
    "halt",
]


@dataclass
class OverpassConfig:
    """Configuration for Overpass API client."""
    
    base_url: str = DEFAULT_OVERPASS_URL
    timeout_sec: float = 30.0
    max_retries: int = 2
    retry_delay_sec: float = 2.0


class OverpassError(Exception):
    """Exception raised for Overpass API errors."""
    
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class OSMClient:
    """
    Async client for OpenStreetMap Overpass API.
    
    Fetches road network topology within a radius of a center point,
    including highways, traffic signals, and nearby institutions.
    
    Usage:
        client = OverpassClient()
        data = await client.fetch_highways(lat=12.9172, lon=77.6412, radius_m=2500)
    """
    
    def __init__(self, config: OverpassConfig | None = None):
        self.config = config or OverpassConfig()
        self._client: httpx.AsyncClient | None = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.timeout_sec),
                headers={"User-Agent": "AXIOM-Urban/2.0"},
            )
        return self._client
    
    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
    
    def _build_highway_query(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        road_types: list[RoadType] | None = None,
    ) -> str:
        """
        Build Overpass QL query for highways and related features.
        
        Args:
            lat: Center latitude
            lon: Center longitude  
            radius_m: Search radius in meters
            road_types: Optional list of road types to filter by
        
        Returns a query that fetches:
        - Highway ways filtered by road type
        - All nodes referenced by those ways
        - Traffic signals
        - Nearby institutions (schools, hospitals)
        """
        # Highway type filter - use road types if provided
        if road_types:
            highway_tags = get_osm_filter_tags(road_types)
        else:
            highway_tags = HIGHWAY_TYPES
        
        highway_filter = "|".join(highway_tags)
        
        # POI filters
        amenity_filter = "|".join(AMENITY_POIS)
        shop_filter = "|".join(SHOP_POIS)
        leisure_filter = "|".join(LEISURE_POIS)
        tourism_filter = "|".join(TOURISM_POIS)
        public_transport_filter = "|".join(PUBLIC_TRANSPORT_POIS)
        railway_filter = "|".join(RAILWAY_POIS)
        
        query = f"""
[out:json][timeout:{int(self.config.timeout_sec)}];
(
  // Highway ways within radius (filtered by road type)
  way["highway"~"^({highway_filter})$"](around:{radius_m},{lat},{lon});
  
  // Traffic signals within radius
  node["highway"="traffic_signals"](around:{radius_m},{lat},{lon});
  
  // Traffic-generating POIs within radius (for friction analysis)
  node["amenity"~"^({amenity_filter})$"](around:{radius_m},{lat},{lon});
  way["amenity"~"^({amenity_filter})$"](around:{radius_m},{lat},{lon});

  node["shop"~"^({shop_filter})$"](around:{radius_m},{lat},{lon});
  way["shop"~"^({shop_filter})$"](around:{radius_m},{lat},{lon});

  node["leisure"~"^({leisure_filter})$"](around:{radius_m},{lat},{lon});
  way["leisure"~"^({leisure_filter})$"](around:{radius_m},{lat},{lon});

  node["tourism"~"^({tourism_filter})$"](around:{radius_m},{lat},{lon});
  way["tourism"~"^({tourism_filter})$"](around:{radius_m},{lat},{lon});

  node["public_transport"~"^({public_transport_filter})$"](around:{radius_m},{lat},{lon});
  way["public_transport"~"^({public_transport_filter})$"](around:{radius_m},{lat},{lon});

  node["railway"~"^({railway_filter})$"](around:{radius_m},{lat},{lon});
  way["railway"~"^({railway_filter})$"](around:{radius_m},{lat},{lon});
);
// Recursively fetch all referenced nodes
(._;>;);
out body;
"""
        return query.strip()
    
    async def fetch_highways(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        road_types: list[RoadType] | None = None,
    ) -> dict[str, Any]:
        """
        Fetch highway network data from Overpass API.
        
        Args:
            lat: Center latitude (WGS84)
            lon: Center longitude (WGS84)
            radius_m: Search radius in meters (50-1500)
            road_types: Optional list of road types to filter by.
                       If None or empty, uses default highway types.
                       Use [RoadType.ALL] to fetch all road types.
        
        Returns:
            Overpass JSON response with elements (nodes and ways)
        
        Raises:
            OverpassError: If the API request fails
            ValueError: If parameters are invalid
        """
        # Validate inputs
        if not (-90 <= lat <= 90):
            raise ValueError(f"Invalid latitude: {lat}")
        if not (-180 <= lon <= 180):
            raise ValueError(f"Invalid longitude: {lon}")
        if not (50 <= radius_m <= 1500):
            raise ValueError(f"Radius must be 50-1500m, got: {radius_m}")
        
        query = self._build_highway_query(lat, lon, radius_m, road_types)
        
        # Build road type description for logging
        road_type_desc = "default"
        if road_types:
            road_type_desc = ",".join(rt.value for rt in road_types)
        
        logger.info(
            "Fetching OSM data",
            extra={
                "lat": lat,
                "lon": lon,
                "radius_m": radius_m,
                "road_types": road_type_desc,
            },
        )
        
        return await self._make_request(query)

    async def fetch_corridor(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        road_types: list[RoadType] | None = None,
    ) -> dict[str, Any]:
        """Backward-compatible alias for fetch_highways."""
        return await self.fetch_highways(lat=lat, lon=lon, radius_m=radius_m, road_types=road_types)

    async def _make_request(self, query: str) -> dict[str, Any]:
        """Backward-compatible request hook for tests."""
        return await self._execute_query(query)
    
    async def _execute_query(self, query: str) -> dict[str, Any]:
        """
        Execute Overpass query with retry logic and circuit breaker.
        
        The circuit breaker opens after repeated failures, causing
        fast-fail responses instead of waiting for timeouts.
        
        Args:
            query: Overpass QL query string
        
        Returns:
            Parsed JSON response
        
        Raises:
            OverpassError: If all retries fail or circuit is open
        """
        from app.infrastructure.external.circuit_breaker import (
            osm_breaker,
            CircuitBreakerError,
        )

        try:
            async with osm_breaker:
                return await self._execute_query_inner(query)
        except CircuitBreakerError:
            raise OverpassError(
                "OSM Overpass circuit breaker is open - too many recent failures"
            )

    async def _execute_query_inner(self, query: str) -> dict[str, Any]:
        """Inner query execution with retry logic."""
        client = await self._get_client()
        last_error: Exception | None = None

        async def _try_base(base_url: str) -> dict[str, Any] | None:
            nonlocal last_error
            for attempt in range(self.config.max_retries + 1):
                try:
                    response = await client.post(
                        base_url,
                        data={"data": query},
                    )

                    if response.status_code == 200:
                        data = response.json()

                        # Validate response structure
                        if "elements" not in data:
                            raise OverpassError("Invalid response: missing 'elements'")

                        logger.info(
                            "OSM data fetched successfully",
                            extra={"element_count": len(data["elements"])},
                        )
                        return data

                    if response.status_code == 429:
                        wait_time = self.config.retry_delay_sec * (attempt + 1)
                        logger.warning(
                            f"Rate limited on {base_url}, waiting {wait_time}s before retry"
                        )
                        await asyncio.sleep(wait_time)
                        continue

                    if response.status_code == 400:
                        raise OverpassError(
                            f"Invalid query: {response.text}",
                            status_code=400,
                        )

                    raise OverpassError(
                        f"API error: {response.status_code}",
                        status_code=response.status_code,
                    )

                except httpx.TimeoutException as e:
                    last_error = e
                    logger.warning(
                        f"Timeout on {base_url} attempt {attempt + 1}/{self.config.max_retries + 1}"
                    )
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.retry_delay_sec)

                except httpx.RequestError as e:
                    last_error = e
                    logger.warning(
                        f"Request error on {base_url} attempt {attempt + 1}: {e}"
                    )
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.retry_delay_sec)

                except OverpassError as e:
                    last_error = e
                    if e.status_code == 504 and attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.retry_delay_sec)
                        continue
                    break
            return None

        for base_url in OVERPASS_ENDPOINTS:
            result = await _try_base(base_url)
            if result is not None:
                return result

        raise OverpassError(
            f"Failed after {self.config.max_retries + 1} attempts: {last_error}"
        )
    
    async def __aenter__(self) -> "OSMClient":
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, *args) -> None:
        """Async context manager exit."""
        await self.close()


# Backward-compatible alias for older imports/tests
OverpassClient = OSMClient
