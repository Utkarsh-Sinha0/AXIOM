import logging
from typing import Any, Dict, Optional
from urllib.parse import quote

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MAPBOX_GEOCODE_URL = "https://api.mapbox.com/geocoding/v5/mapbox.places"


class GeocodingService:
    """
    Service for resolving natural language queries to geographic coordinates.

    Uses Mapbox Geocoding API exclusively.  A valid Mapbox public token
    (``mapbox_public_token``) is required.
    """

    def __init__(self):
        self._settings = get_settings()

    async def geocode(self, query: str) -> Optional[Dict[str, float]]:
        """
        Convert location name to coordinates (lat, lng, bounds).

        Raises ``RuntimeError`` when no Mapbox token is configured - callers
        should surface this as a configuration error.
        """
        query = query.lower().strip()

        token = (self._settings.mapbox_public_token or "").strip()
        if not token:
            raise RuntimeError(
                "Mapbox public token is not configured.  Set MAPBOX_PUBLIC_TOKEN "
                "in the environment to enable geocoding."
            )

        try:
            url = f"{_MAPBOX_GEOCODE_URL}/{quote(query)}.json"
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    url,
                    params={
                        "access_token": token,
                        "limit": 1,
                    },
                )
            resp.raise_for_status()
            data = resp.json()
            feats = data.get("features") or []
            if feats:
                f0 = feats[0]
                center = f0.get("center") or []
                bbox = f0.get("bbox") or []
                if len(center) == 2:
                    lon, lat = float(center[0]), float(center[1])
                    out: Dict[str, Any] = {"lat": lat, "lng": lon}
                    if len(bbox) == 4:
                        # Mapbox bbox: [minLon, minLat, maxLon, maxLat]
                        out["bounds"] = [float(bbox[1]), float(bbox[0]), float(bbox[3]), float(bbox[2])]
                    return out  # type: ignore[return-value]
        except RuntimeError:
            raise
        except Exception as exc:
            logger.warning("Mapbox geocoding failed for query %r: %s", query, exc)

        # No result from Mapbox - return None so the caller can prompt user.
        return None

    async def infer_path_from_to(self, origin: str, destination: str) -> Optional[Dict[str, Any]]:
        """
        Infer a route corridor between two named points.
        Useful for "Analyze from X to Y" queries.
        """
        start = await self.geocode(origin)
        end = await self.geocode(destination)
        
        if not start or not end:
            return None
            
        return {
            "origin": start,
            "destination": end,
            # Simple bounding box covering both with margin
            "bounds": [
                min(start["bounds"][0], end["bounds"][0]),
                min(start["bounds"][1], end["bounds"][1]),
                max(start["bounds"][2], end["bounds"][2]),
                max(start["bounds"][3], end["bounds"][3])
            ]
        }

# Global Instance
geocoding_service = GeocodingService()
