"""Compatibility re-export for app.services.external.vehicle_stats"""
from app.infrastructure.external.vehicle_stats import (
    VehicleStatsClient,
    VehicleStats,
    VahanData,
)

__all__ = ["VehicleStatsClient", "VehicleStats", "VahanData"]
