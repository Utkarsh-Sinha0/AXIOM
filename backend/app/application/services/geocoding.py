"""
AXIOM Urban V3.0 - Reverse Geocoding Service

Converts coordinates to human-readable location names using Nominatim/Mapbox.
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Optional
from functools import lru_cache

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class LocationInfo:
    """Detailed location information from reverse geocoding."""
    display_name: str
    road: Optional[str] = None
    junction: Optional[str] = None
    suburb: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postcode: Optional[str] = None
    # Country name if available from the provider; None when unavailable.
    country: Optional[str] = None
    latitude: float = 0.0
    longitude: float = 0.0
    source: str = "nominatim"
    
    @property
    def short_name(self) -> str:
        """Get a concise location name."""
        if self.junction:
            return f"{self.junction}, {self.city or self.suburb or ''}"
        if self.road:
            return f"{self.road}, {self.suburb or self.city or ''}"
        return self.display_name.split(",")[0]
    
    @property
    def full_address(self) -> str:
        """Get full formatted address."""
        parts = [p for p in [
            self.road or self.junction,
            self.suburb,
            self.city,
            self.state,
            self.postcode,
        ] if p]
        return ", ".join(parts) if parts else self.display_name


class ReverseGeocoder:
    """
    Reverse geocoding service for converting coordinates to location names.
    
    Supports multiple providers:
    - Nominatim (OpenStreetMap) - free, rate-limited
    - Mapbox - requires API key, higher limits
    """
    
    NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
    MAPBOX_URL = "https://api.mapbox.com/geocoding/v5/mapbox.places"
    
    # Rate limiting: 1 request per second for Nominatim
    _last_request_time: float = 0.0
    _rate_limit_seconds: float = 1.1
    
    def __init__(
        self,
        provider: str = "nominatim",
        mapbox_token: Optional[str] = None,
        cache_size: int = 1000,
    ):
        """
        Initialize the geocoder.
        
        Args:
            provider: 'nominatim' or 'mapbox'
            mapbox_token: Mapbox API token (required for mapbox provider)
            cache_size: Number of results to cache
        """
        self.provider = provider
        settings = get_settings()
        self.mapbox_token = mapbox_token or settings.mapbox_access_token or None
        self._cache: dict[str, LocationInfo] = {}
        self._cache_size = cache_size
        
    async def get_location(
        self,
        lat: float,
        lon: float,
        language: str = "en",
    ) -> LocationInfo:
        """
        Get location information for coordinates.
        
        Args:
            lat: Latitude
            lon: Longitude
            language: Response language (default: English)
            
        Returns:
            LocationInfo with address details
        """
        # Check cache first
        cache_key = f"{lat:.6f},{lon:.6f}"
        if cache_key in self._cache:
            logger.debug(f"Cache hit for {cache_key}")
            return self._cache[cache_key]
        
        # Rate limit for Nominatim
        if self.provider == "nominatim":
            await self._rate_limit()
        
        from app.infrastructure.external.circuit_breaker import (
            geocoding_breaker,
            CircuitBreakerError,
        )

        try:
            async with geocoding_breaker:
                if self.provider == "mapbox" and self.mapbox_token:
                    location = await self._geocode_mapbox(lat, lon, language)
                else:
                    location = await self._geocode_nominatim(lat, lon, language)
            
            # Cache result
            if len(self._cache) >= self._cache_size:
                # Remove oldest entry (simple LRU)
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
            self._cache[cache_key] = location
            
            return location

        except CircuitBreakerError:
            logger.warning("Geocoding circuit breaker open for %s, %s", lat, lon)
            return LocationInfo(
                display_name=f"Location ({lat:.4f}, {lon:.4f})",
                latitude=lat,
                longitude=lon,
                source="circuit_breaker_fallback",
            )
            
        except Exception as e:
            logger.error(f"Geocoding failed for {lat}, {lon}: {e}")
            # Return fallback
            return LocationInfo(
                display_name=f"Location ({lat:.4f}, {lon:.4f})",
                latitude=lat,
                longitude=lon,
                source="fallback",
            )
    
    async def get_junction_name(
        self,
        lat: float,
        lon: float,
    ) -> str:
        """
        Get a concise junction/road name for coordinates.
        
        Args:
            lat: Latitude
            lon: Longitude
            
        Returns:
            Human-readable location name
        """
        location = await self.get_location(lat, lon)
        return location.short_name
    
    async def _geocode_nominatim(
        self,
        lat: float,
        lon: float,
        language: str,
    ) -> LocationInfo:
        """Use Nominatim API for reverse geocoding."""
        params = {
            "lat": lat,
            "lon": lon,
            "format": "jsonv2",
            "addressdetails": 1,
            "accept-language": language,
            "zoom": 18,  # Street level detail
        }
        
        headers = {
            "User-Agent": "AXIOM-Urban/3.0 (Traffic Analysis Tool)",
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.NOMINATIM_URL,
                params=params,
                headers=headers,
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()
        
        address = data.get("address", {})
        
        return LocationInfo(
            display_name=data.get("display_name", "Unknown"),
            road=address.get("road") or address.get("highway"),
            junction=address.get("junction"),
            suburb=address.get("suburb") or address.get("neighbourhood"),
            city=address.get("city") or address.get("town") or address.get("village"),
            state=address.get("state"),
            postcode=address.get("postcode"),
            country=address.get("country"),
            latitude=lat,
            longitude=lon,
            source="nominatim",
        )
    
    async def _geocode_mapbox(
        self,
        lat: float,
        lon: float,
        language: str,
    ) -> LocationInfo:
        """Use Mapbox API for reverse geocoding."""
        url = f"{self.MAPBOX_URL}/{lon},{lat}.json"
        params = {
            "access_token": self.mapbox_token,
            "types": "address,poi,neighborhood,locality",
            "language": language,
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, timeout=10.0)
            response.raise_for_status()
            data = response.json()
        
        features = data.get("features", [])
        if not features:
            return LocationInfo(
                display_name=f"Location ({lat:.4f}, {lon:.4f})",
                latitude=lat,
                longitude=lon,
                source="mapbox",
            )
        
        feature = features[0]
        context = {c["id"].split(".")[0]: c["text"] for c in feature.get("context", [])}
        
        return LocationInfo(
            display_name=feature.get("place_name", "Unknown"),
            road=feature.get("text"),
            suburb=context.get("neighborhood") or context.get("locality"),
            city=context.get("place"),
            state=context.get("region"),
            postcode=context.get("postcode"),
            country=context.get("country"),
            latitude=lat,
            longitude=lon,
            source="mapbox",
        )
    
    async def _rate_limit(self) -> None:
        """Enforce rate limiting for Nominatim."""
        import time
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self._rate_limit_seconds:
            await asyncio.sleep(self._rate_limit_seconds - elapsed)
        self._last_request_time = time.time()
    
    def clear_cache(self) -> None:
        """Clear the geocoding cache."""
        self._cache.clear()
    
    @property
    def cache_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        return {
            "size": len(self._cache),
            "max_size": self._cache_size,
            "provider": self.provider,
        }


# Convenience function
async def get_location_name(lat: float, lon: float) -> str:
    """
    Quick reverse geocoding to get location name.
    
    Args:
        lat: Latitude
        lon: Longitude
        
    Returns:
        Human-readable location name
    """
    geocoder = ReverseGeocoder()
    return await geocoder.get_junction_name(lat, lon)
