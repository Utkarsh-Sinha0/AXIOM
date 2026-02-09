"""Compatibility re-export for app.services.external"""
from app.services.external.vehicle_stats import VehicleStatsClient, VehicleStats, VahanData

__all__ = ["VehicleStatsClient", "VehicleStats", "VahanData"]
