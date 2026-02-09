"""Compatibility re-export for app.services.junction_ai"""
from app.application.services.junction_ai import (
    JunctionAIService,
    AIDesignSuggestion,
    DesignModification,
)

__all__ = ["JunctionAIService", "AIDesignSuggestion", "DesignModification"]
