"""Compatibility re-export for app.services.junction_detector"""
from app.application.services.junction_detector import (
    JunctionDetector,
    JunctionNode,
    JunctionDetectionResult,
)

# Alias for backward compatibility
JunctionInfo = JunctionNode

__all__ = ["JunctionDetector", "JunctionInfo", "JunctionNode", "JunctionDetectionResult"]
