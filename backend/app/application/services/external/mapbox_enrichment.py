"""
AXIOM Urban V4.0 - Mapbox Enrichment Service

Comprehensive Mapbox API integration for location intelligence.
Uses Isochrone, Matrix, Tilequery, and enhanced Directions/Geocoding
APIs to auto-fill analysis parameters and enrich reports.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MAPBOX_BASE = "https://api.mapbox.com"


@dataclass
class IsochroneResult:
    """Isochrone polygon result."""
    minutes: int
    geometry: dict[str, Any]  # GeoJSON Polygon
    area_sq_km: float | None = None


@dataclass
class MatrixEntry:
    """Single cell in a travel-time matrix."""
    origin_idx: int
    dest_idx: int
    duration_sec: float
    distance_m: float


@dataclass
class TilequeryFeature:
    """Feature returned from Tilequery."""
    layer: str
    properties: dict[str, Any]
    geometry: dict[str, Any]
    distance_m: float


@dataclass
class POISummary:
    """Summary of Points of Interest near a location."""
    schools: int = 0
    hospitals: int = 0
    commercial: int = 0
    bus_stops: int = 0
    restaurants: int = 0
    parks: int = 0
    total: int = 0
    estimated_pedestrian_volume_pph: int = 0


@dataclass
class RoadAttributes:
    """Road attributes derived from Mapbox/OSM data."""
    road_class: str | None = None
    lane_count: int | None = None
    speed_limit_kph: int | None = None
    surface: str | None = None
    one_way: bool | None = None
    name: str | None = None


@dataclass
class CongestionProfile:
    """Traffic congestion profile across time periods."""
    location_name: str | None = None
    samples: list[dict[str, Any]] = field(default_factory=list)
    am_peak_speed_kph: float | None = None
    pm_peak_speed_kph: float | None = None
    off_peak_speed_kph: float | None = None
    congestion_index: float | None = None  # 0-1, higher = more congested


@dataclass
class EnrichmentResult:
    """Combined enrichment data from all Mapbox APIs."""
    isochrones: list[IsochroneResult] = field(default_factory=list)
    travel_matrix: list[MatrixEntry] = field(default_factory=list)
    road_attributes: list[RoadAttributes] = field(default_factory=list)
    poi_summary: POISummary = field(default_factory=POISummary)
    congestion_profile: CongestionProfile = field(default_factory=CongestionProfile)
    place_context: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "isochrones": [
                {"minutes": iso.minutes, "geometry": iso.geometry, "area_sq_km": iso.area_sq_km}
                for iso in self.isochrones
            ],
            "travel_matrix": [
                {"origin": m.origin_idx, "dest": m.dest_idx, "duration_sec": m.duration_sec, "distance_m": m.distance_m}
                for m in self.travel_matrix
            ],
            "road_attributes": [
                {k: v for k, v in ra.__dict__.items() if v is not None}
                for ra in self.road_attributes
            ],
            "poi_summary": self.poi_summary.__dict__,
            "congestion_profile": {
                "am_peak_speed_kph": self.congestion_profile.am_peak_speed_kph,
                "pm_peak_speed_kph": self.congestion_profile.pm_peak_speed_kph,
                "off_peak_speed_kph": self.congestion_profile.off_peak_speed_kph,
                "congestion_index": self.congestion_profile.congestion_index,
                "samples": self.congestion_profile.samples,
            },
            "place_context": self.place_context,
            "errors": self.errors,
            "sources": self.sources,
        }


class MapboxEnrichmentService:
    """
    Comprehensive Mapbox API integration service.

    Provides:
    - Isochrone API: Drive-time polygons around a point
    - Matrix API: Travel-time matrices between junctions
    - Tilequery API: Road attributes and POI density
    - Enhanced Geocoding: Full place context
    - Enhanced Directions: Congestion profiles
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._token = (
            self._settings.mapbox_access_token
            or self._settings.mapbox_public_token
            or ""
        ).strip()
        self._timeout = self._settings.external_data_timeout_sec

    @property
    def is_available(self) -> bool:
        return bool(self._token)

    # ------------------------------------------------------------------
    # Public orchestration
    # ------------------------------------------------------------------

    async def enrich(
        self,
        lat: float,
        lon: float,
        radius_m: int = 500,
        junction_coords: list[tuple[float, float]] | None = None,
    ) -> EnrichmentResult:
        """Run all enrichment queries for a location.

        Args:
            lat: Latitude of analysis center.
            lon: Longitude of analysis center.
            radius_m: Analysis radius in meters.
            junction_coords: Optional list of (lat, lon) for junction matrix.
        """
        result = EnrichmentResult()
        if not self.is_available:
            result.errors.append("Mapbox token not configured; enrichment skipped.")
            return result

        # Run independent queries concurrently (using sequential for safety)
        await self._fetch_isochrones(lat, lon, result)
        await self._fetch_tilequery(lat, lon, radius_m, result)
        await self._fetch_place_context(lat, lon, result)
        await self._fetch_congestion_profile(lat, lon, radius_m, result)

        if junction_coords and len(junction_coords) >= 2:
            await self._fetch_matrix(junction_coords, result)

        return result

    # ------------------------------------------------------------------
    # Isochrone API
    # ------------------------------------------------------------------

    async def _fetch_isochrones(
        self,
        lat: float,
        lon: float,
        result: EnrichmentResult,
    ) -> None:
        """Fetch isochrone polygons (5/10/15 min drive time)."""
        contours = [5, 10, 15]
        url = f"{_MAPBOX_BASE}/isochrone/v1/mapbox/driving/{lon},{lat}"
        params = {
            "contours_minutes": ",".join(str(c) for c in contours),
            "polygons": "true",
            "access_token": self._token,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            features = data.get("features") or []
            for feat in features:
                props = feat.get("properties") or {}
                minutes = props.get("contour")
                geometry = feat.get("geometry")
                if minutes is not None and geometry:
                    area = self._polygon_area_sq_km(geometry) if geometry.get("type") == "Polygon" else None
                    result.isochrones.append(IsochroneResult(
                        minutes=int(minutes),
                        geometry=geometry,
                        area_sq_km=round(area, 3) if area else None,
                    ))
            result.sources.append("mapbox_isochrone")
        except Exception as exc:
            result.errors.append(f"isochrone_failed: {exc}")

    # ------------------------------------------------------------------
    # Matrix API
    # ------------------------------------------------------------------

    async def _fetch_matrix(
        self,
        coords: list[tuple[float, float]],
        result: EnrichmentResult,
    ) -> None:
        """Compute travel-time matrix between junction coordinates."""
        if len(coords) > 25:
            coords = coords[:25]  # Mapbox limit

        coord_str = ";".join(f"{lon},{lat}" for lat, lon in coords)
        url = f"{_MAPBOX_BASE}/directions-matrix/v1/mapbox/driving/{coord_str}"
        params = {
            "annotations": "duration,distance",
            "access_token": self._token,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            durations = data.get("durations") or []
            distances = data.get("distances") or []

            for i, row_d in enumerate(durations):
                row_dist = distances[i] if i < len(distances) else []
                for j, dur in enumerate(row_d):
                    if i != j and dur is not None:
                        dist = row_dist[j] if j < len(row_dist) else 0
                        result.travel_matrix.append(MatrixEntry(
                            origin_idx=i, dest_idx=j,
                            duration_sec=dur, distance_m=dist or 0,
                        ))
            result.sources.append("mapbox_matrix")
        except Exception as exc:
            result.errors.append(f"matrix_failed: {exc}")

    # ------------------------------------------------------------------
    # Tilequery API - road attributes and POIs
    # ------------------------------------------------------------------

    async def _fetch_tilequery(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        result: EnrichmentResult,
    ) -> None:
        """Query Mapbox vector tiles for road attributes and POIs."""
        # Query road layers
        await self._tilequery_roads(lat, lon, radius_m, result)
        # Query POI layers
        await self._tilequery_pois(lat, lon, radius_m, result)

    async def _tilequery_roads(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        result: EnrichmentResult,
    ) -> None:
        """Query road attributes from Mapbox Streets tileset."""
        url = f"{_MAPBOX_BASE}/v4/mapbox.mapbox-streets-v8/tilequery/{lon},{lat}.json"
        params = {
            "radius": min(radius_m, 500),
            "limit": 20,
            "layers": "road",
            "access_token": self._token,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            features = data.get("features") or []
            for feat in features:
                props = feat.get("properties") or {}
                tilequery_props = props.get("tilequery") or {}

                road_class = props.get("class") or props.get("type")
                lanes_raw = props.get("lanes")
                speed_raw = props.get("speed_limit") or props.get("maxspeed")

                ra = RoadAttributes(
                    road_class=road_class,
                    lane_count=int(lanes_raw) if lanes_raw else None,
                    speed_limit_kph=int(speed_raw) if speed_raw else None,
                    surface=props.get("surface"),
                    one_way=props.get("oneway") in (True, "yes", 1),
                    name=props.get("name"),
                )
                result.road_attributes.append(ra)

            result.sources.append("mapbox_tilequery_roads")
        except Exception as exc:
            result.errors.append(f"tilequery_roads_failed: {exc}")

    async def _tilequery_pois(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        result: EnrichmentResult,
    ) -> None:
        """Query POIs from Mapbox Streets tileset for pedestrian estimation."""
        url = f"{_MAPBOX_BASE}/v4/mapbox.mapbox-streets-v8/tilequery/{lon},{lat}.json"
        params = {
            "radius": min(radius_m, 1000),
            "limit": 50,
            "layers": "poi_label",
            "access_token": self._token,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            features = data.get("features") or []
            poi = POISummary()

            for feat in features:
                props = feat.get("properties") or {}
                maki = (props.get("maki") or props.get("type") or "").lower()
                category = (props.get("category_en") or "").lower()

                if any(k in maki or k in category for k in ("school", "college", "university")):
                    poi.schools += 1
                elif any(k in maki or k in category for k in ("hospital", "doctor", "clinic")):
                    poi.hospitals += 1
                elif any(k in maki or k in category for k in ("shop", "store", "mall", "market", "commercial")):
                    poi.commercial += 1
                elif any(k in maki or k in category for k in ("bus", "transit", "station")):
                    poi.bus_stops += 1
                elif any(k in maki or k in category for k in ("restaurant", "cafe", "food")):
                    poi.restaurants += 1
                elif any(k in maki or k in category for k in ("park", "garden")):
                    poi.parks += 1

            poi.total = len(features)
            # Pedestrian volume estimation from POI density
            # Schools ~300 pph, hospitals ~200, commercial ~150, bus stops ~250, restaurants ~80
            poi.estimated_pedestrian_volume_pph = (
                poi.schools * 300
                + poi.hospitals * 200
                + poi.commercial * 150
                + poi.bus_stops * 250
                + poi.restaurants * 80
                + poi.parks * 50
            )

            result.poi_summary = poi
            result.sources.append("mapbox_tilequery_pois")
        except Exception as exc:
            result.errors.append(f"tilequery_pois_failed: {exc}")

    # ------------------------------------------------------------------
    # Enhanced Geocoding - place context
    # ------------------------------------------------------------------

    async def _fetch_place_context(
        self,
        lat: float,
        lon: float,
        result: EnrichmentResult,
    ) -> None:
        """Fetch full place context via reverse geocoding."""
        url = f"{_MAPBOX_BASE}/geocoding/v5/mapbox.places/{lon},{lat}.json"
        params = {
            "access_token": self._token,
            "types": "address,neighborhood,locality,place,district,region,country",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            features = data.get("features") or []
            context: dict[str, Any] = {}

            for feat in features:
                place_type = (feat.get("place_type") or [None])[0]
                if place_type:
                    context[place_type] = {
                        "name": feat.get("text"),
                        "full_name": feat.get("place_name"),
                    }

            result.place_context = context
            result.sources.append("mapbox_geocoding_context")
        except Exception as exc:
            result.errors.append(f"place_context_failed: {exc}")

    # ------------------------------------------------------------------
    # Congestion profile from Directions API
    # ------------------------------------------------------------------

    async def _fetch_congestion_profile(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        result: EnrichmentResult,
    ) -> None:
        """Sample traffic speeds across multiple directions to build congestion profile."""
        delta = max(0.003, min(0.01, radius_m / 111320))

        route_pairs = [
            ((lat + delta, lon), (lat - delta, lon), "N-S"),
            ((lat, lon + delta), (lat, lon - delta), "E-W"),
            ((lat + delta, lon + delta), (lat - delta, lon - delta), "NE-SW"),
        ]

        base_url = self._settings.mapbox_directions_base_url.rstrip("/")
        profile = CongestionProfile()
        all_speeds: list[float] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for origin, dest, direction in route_pairs:
                coord_str = f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}"
                url = f"{base_url}/driving-traffic/{coord_str}"
                params = {
                    "access_token": self._token,
                    "overview": "full",
                    "annotations": "congestion,speed,duration,distance",
                }

                try:
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                    data = resp.json()

                    routes = data.get("routes") or []
                    if not routes:
                        continue

                    route = routes[0]
                    distance = route.get("distance")
                    duration = route.get("duration")

                    speed_kph = None
                    if distance and duration and duration > 0:
                        speed_kph = round((distance / 1000) / (duration / 3600), 2)
                        all_speeds.append(speed_kph)

                    # Extract congestion annotations
                    legs = route.get("legs") or []
                    congestion_segments = []
                    for leg in legs:
                        annotation = leg.get("annotation") or {}
                        congestion_segments.extend(annotation.get("congestion") or [])

                    profile.samples.append({
                        "direction": direction,
                        "speed_kph": speed_kph,
                        "distance_m": distance,
                        "duration_sec": duration,
                        "congestion_segments": congestion_segments,
                    })

                except Exception as exc:
                    result.errors.append(f"congestion_profile_{direction}_failed: {exc}")

        if all_speeds:
            avg_speed = sum(all_speeds) / len(all_speeds)
            # Rough congestion index: assume free-flow ~60 kph in urban areas
            free_flow_est = 60.0
            profile.congestion_index = round(max(0.0, min(1.0, 1.0 - (avg_speed / free_flow_est))), 3)

            # Assign to time periods (current snapshot approximation)
            profile.off_peak_speed_kph = round(avg_speed, 2)
            # AM/PM peak estimates: reduce by congestion factor
            peak_factor = 0.7 if profile.congestion_index > 0.3 else 0.85
            profile.am_peak_speed_kph = round(avg_speed * peak_factor, 2)
            profile.pm_peak_speed_kph = round(avg_speed * (peak_factor - 0.05), 2)

        result.congestion_profile = profile
        result.sources.append("mapbox_directions_congestion")

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    @staticmethod
    def _polygon_area_sq_km(geometry: dict[str, Any]) -> float | None:
        """Approximate area of a GeoJSON Polygon in sq km using Shoelace formula."""
        coords = geometry.get("coordinates")
        if not coords or not coords[0]:
            return None
        ring = coords[0]  # outer ring
        n = len(ring)
        if n < 3:
            return None

        # Convert to approximate meters using center latitude
        center_lat = sum(p[1] for p in ring) / n
        m_per_deg_lat = 111320.0
        m_per_deg_lon = 111320.0 * math.cos(math.radians(center_lat))

        area = 0.0
        for i in range(n):
            j = (i + 1) % n
            xi = ring[i][0] * m_per_deg_lon
            yi = ring[i][1] * m_per_deg_lat
            xj = ring[j][0] * m_per_deg_lon
            yj = ring[j][1] * m_per_deg_lat
            area += xi * yj - xj * yi

        area_sq_m = abs(area) / 2.0
        return area_sq_m / 1e6
