"""Compatibility re-export for app.services.junction_matcher"""
from app.application.services.junction_matcher import (
    JunctionMatcher,
    JunctionMatch,
    DesignRecommendation,
)

__all__ = ["JunctionMatcher", "JunctionMatch", "DesignRecommendation"]
