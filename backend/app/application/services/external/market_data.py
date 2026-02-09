"""
AXIOM Urban V3.0 - External Market Data Service

Fetches external traffic and context signals to enrich analysis inputs.
Sources include Mapbox Directions (traffic speed snapshots) and Open-Meteo.
Optionally summarizes the snapshot using Gemini for explainability.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.gemini_client import GeminiClient, GeminiError
from app.core.config import get_settings
from app.application.services.geocoding import ReverseGeocoder
from app.infrastructure.database.models.jobs import AnalysisJob

logger = logging.getLogger(__name__)


@dataclass
class MarketDataSnapshot:
    """Container for external snapshot data."""

    sources: list[str]
    fetched_at: str
    location_name: str | None
    weather: dict[str, Any] | None
    speed_samples_kph: list[float]
    avg_speed_kph: float | None
    summary: str | None
    errors: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sources": self.sources,
            "fetched_at": self.fetched_at,
            "location_name": self.location_name,
            "weather": self.weather,
            "speed_samples_kph": self.speed_samples_kph,
            "avg_speed_kph": self.avg_speed_kph,
            "summary": self.summary,
            "errors": self.errors,
        }


class ExternalMarketDataService:
    """
    External data enrichment service.

    Fetches:
    - Open-Meteo current weather (no API key required)
    - Mapbox Directions traffic speeds (requires Mapbox token)
    - Gemini summary of the fetched snapshot (optional)
    """

    OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, session: AsyncSession):
        self.session = session
        self.settings = get_settings()
        self.geocoder = ReverseGeocoder()

    async def collect_and_persist(
        self,
        job_id: str,
        lat: float,
        lon: float,
        radius_m: int,
    ) -> dict[str, Any]:
        """Collect external data and persist to job input params."""
        snapshot = await self.collect(lat=lat, lon=lon, radius_m=radius_m)

        job_uuid: UUID | None = None
        try:
            job_uuid = UUID(str(job_id))
        except (ValueError, TypeError):
            logger.warning(f"External data persistence skipped: invalid job_id {job_id}")

        job = await self.session.get(AnalysisJob, job_uuid) if job_uuid else None
        if not job:
            return snapshot.to_dict()

        params = dict(job.input_params or {})
        params["external_data"] = snapshot.to_dict()
        if snapshot.location_name:
            params.setdefault("location_name", snapshot.location_name)
        job.input_params = params
        await self.session.commit()

        return snapshot.to_dict()

    async def collect(
        self,
        lat: float,
        lon: float,
        radius_m: int,
    ) -> MarketDataSnapshot:
        """Collect external signals for a location."""
        sources: list[str] = []
        errors: list[str] = []

        fetched_at = datetime.now(timezone.utc).isoformat()

        location_name = None
        try:
            location = await self.geocoder.get_location(lat, lon)
            location_name = location.short_name
        except Exception as exc:
            errors.append(f"reverse_geocode_failed: {exc}")

        weather = await self._fetch_weather(lat, lon, errors)
        if weather:
            sources.append("open_meteo")

        speed_samples = await self._fetch_mapbox_speed_samples(lat, lon, radius_m, errors)
        if speed_samples:
            sources.append("mapbox_directions")

        avg_speed = round(sum(speed_samples) / len(speed_samples), 2) if speed_samples else None

        summary = await self._summarize_with_gemini(
            location_name=location_name,
            weather=weather,
            avg_speed_kph=avg_speed,
            speed_samples=speed_samples,
            errors=errors,
        )

        return MarketDataSnapshot(
            sources=sources,
            fetched_at=fetched_at,
            location_name=location_name,
            weather=weather,
            speed_samples_kph=speed_samples,
            avg_speed_kph=avg_speed,
            summary=summary,
            errors=errors,
        )

    async def _fetch_weather(
        self,
        lat: float,
        lon: float,
        errors: list[str],
    ) -> dict[str, Any] | None:
        """Fetch current weather snapshot from Open-Meteo."""
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,precipitation,weather_code,wind_speed_10m",
        }

        try:
            async with httpx.AsyncClient(timeout=self.settings.external_data_timeout_sec) as client:
                response = await client.get(self.OPEN_METEO_URL, params=params)
                response.raise_for_status()
                data = response.json()

            current = data.get("current") or {}
            return {
                "temperature_c": current.get("temperature_2m"),
                "precipitation_mm": current.get("precipitation"),
                "wind_speed_kph": current.get("wind_speed_10m"),
                "weather_code": current.get("weather_code"),
                "observed_at": current.get("time"),
            }
        except Exception as exc:
            errors.append(f"open_meteo_failed: {exc}")
            return None

    async def _fetch_mapbox_speed_samples(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        errors: list[str],
    ) -> list[float]:
        """Fetch traffic speed samples using Mapbox Directions."""
        token = (self.settings.mapbox_access_token or self.settings.mapbox_public_token or "").strip()
        if not token:
            return []

        delta_lat = max(0.002, min(0.01, radius_m / 111320))
        delta_lon = max(0.002, min(0.01, radius_m / (111320 * max(0.2, abs(__import__("math").cos(lat * 3.14159 / 180))))))

        pairs = [
            ((lat + delta_lat, lon), (lat - delta_lat, lon)),
            ((lat, lon + delta_lon), (lat, lon - delta_lon)),
            ((lat + delta_lat, lon + delta_lon), (lat - delta_lat, lon - delta_lon)),
        ]

        speeds: list[float] = []
        base_url = self.settings.mapbox_directions_base_url.rstrip("/")

        async with httpx.AsyncClient(timeout=self.settings.external_data_timeout_sec) as client:
            for origin, dest in pairs:
                coord_str = f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}"
                url = f"{base_url}/driving-traffic/{coord_str}"
                params = {
                    "access_token": token,
                    "overview": "false",
                    "annotations": "duration,distance",
                }
                try:
                    response = await client.get(url, params=params)
                    response.raise_for_status()
                    data = response.json()
                    routes = data.get("routes") or []
                    if not routes:
                        continue
                    route = routes[0]
                    distance = route.get("distance")
                    duration = route.get("duration")
                    if distance and duration and duration > 0:
                        speed_kph = (distance / 1000) / (duration / 3600)
                        speeds.append(round(speed_kph, 2))
                except Exception as exc:
                    errors.append(f"mapbox_directions_failed: {exc}")

        return speeds

    async def _summarize_with_gemini(
        self,
        location_name: str | None,
        weather: dict[str, Any] | None,
        avg_speed_kph: float | None,
        speed_samples: list[float],
        errors: list[str],
    ) -> str | None:
        """Summarize the external snapshot using Gemini (optional)."""
        if not self.settings.has_gemini_keys:
            return None

        summary_prompt = {
            "location": location_name,
            "weather": weather,
            "avg_speed_kph": avg_speed_kph,
            "speed_samples_kph": speed_samples,
            "errors": errors,
        }

        system_instruction = (
            "You are a traffic analyst summarizing a data snapshot. "
            "Use ONLY the provided fields. If a field is missing, state it plainly. "
            "Do not fabricate numbers or sources."
        )

        try:
            client = GeminiClient()
            response = await client.generate(
                system_instruction=system_instruction,
                messages=[{
                    "role": "user",
                    "content": f"Summarize this snapshot in 2-3 sentences: {summary_prompt}",
                }],
            )
            return response.text.strip() if response.text else None
        except GeminiError as exc:
            logger.warning(f"Gemini summary failed: {exc}")
            return None
