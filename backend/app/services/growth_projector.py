"""Compatibility re-export for app.services.growth_projector"""
from app.application.services.growth_projector import (
    GrowthProjector,
    GrowthProjection,
    GrowthScenario,
    GrowthParameters,
)

# Alias for backward compatibility if needed
GrowthProjectionService = GrowthProjector

__all__ = ["GrowthProjector", "GrowthProjectionService", "GrowthProjection", "GrowthScenario", "GrowthParameters"]
