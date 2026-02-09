"""
AXIOM Urban V3.0 - Config API Endpoint

Provides configuration values to frontend (Sprint 9).
"""

from fastapi import APIRouter, Query
from app.application.services.geocoding import ReverseGeocoder

from app.core.config import get_settings

router = APIRouter(tags=["config"])

STATE_CODE_MAP = {
    "andhra pradesh": "AP",
    "arunachal pradesh": "AR",
    "assam": "AS",
    "bihar": "BR",
    "chhattisgarh": "CG",
    "delhi": "DL",
    "goa": "GA",
    "gujarat": "GJ",
    "haryana": "HR",
    "himachal pradesh": "HP",
    "jharkhand": "JH",
    "karnataka": "KA",
    "kerala": "KL",
    "madhya pradesh": "MP",
    "maharashtra": "MH",
    "manipur": "MN",
    "meghalaya": "ML",
    "mizoram": "MZ",
    "nagaland": "NL",
    "odisha": "OD",
    "orissa": "OD",
    "punjab": "PB",
    "rajasthan": "RJ",
    "sikkim": "SK",
    "tamil nadu": "TN",
    "telangana": "TS",
    "tripura": "TR",
    "uttar pradesh": "UP",
    "uttarakhand": "UK",
    "west bengal": "WB",
    "jammu and kashmir": "JK",
    "ladakh": "LA",
    "puducherry": "PY",
    "chandigarh": "CH",
    "andaman and nicobar islands": "AN",
    "dadra and nagar haveli": "DN",
    "daman and diu": "DD",
    "dadra and nagar haveli and daman and diu": "DN",
    "lakshadweep": "LD",
}


@router.get("/mapbox-token")
async def get_mapbox_token():
    """
    Get Mapbox access token for frontend map initialization.
    
    Returns a public token safe for client-side use.
    The secret token is never exposed.
    """
    settings = get_settings()
    public_token = (settings.mapbox_public_token or "").strip()
    access_token = (settings.mapbox_access_token or "").strip()

    # Only expose a public token (pk.*). Never return secret tokens.
    token = public_token
    if not token and access_token.startswith("pk."):
        token = access_token

    if not token:
        return {"token": None, "available": False}

    return {
        "token": token,
        "available": True,
    }


@router.get("/state-code")
async def get_state_code(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
):
    """
    Infer state code from coordinates to auto-fill RTO state code in UI.
    """
    try:
        geocoder = ReverseGeocoder()
        location = await geocoder.get_location(lat, lon)
        state = (location.state or "").strip().lower()
        mapped = STATE_CODE_MAP.get(state) or STATE_CODE_MAP.get(state.replace("state of ", ""))
        if mapped:
            return {"state_code": mapped, "source": "reverse_geocode"}
    except Exception:
        pass

    return {"state_code": "", "source": "unresolved"}
