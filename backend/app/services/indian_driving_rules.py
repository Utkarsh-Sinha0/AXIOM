"""Compatibility re-export for app.services.indian_driving_rules"""
from app.application.services.indian_driving_rules import (
    IndianDrivingRulesAdapter,
    LHTAdaptation,
    AdaptationNote,
)

__all__ = ["IndianDrivingRulesAdapter", "LHTAdaptation", "AdaptationNote"]
