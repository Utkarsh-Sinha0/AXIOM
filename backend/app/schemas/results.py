"""Compatibility re-export for app.schemas.results."""
from app.application.schemas.results import (
    AnalysisResultsResponse,
    BraessAnalysis,
    CriticalLink,
    Recommendation,
)

__all__ = [
    "AnalysisResultsResponse",
    "BraessAnalysis",
    "CriticalLink",
    "Recommendation",
]
