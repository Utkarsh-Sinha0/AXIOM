"""Compatibility re-export for app.services.geocoding"""
from app.application.services.geocoding import (
    LocationInfo,
    ReverseGeocoder,
    get_location_name,
)

__all__ = ["LocationInfo", "ReverseGeocoder", "get_location_name"]
