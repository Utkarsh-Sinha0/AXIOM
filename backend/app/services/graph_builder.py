"""Compatibility re-export for app.services.graph_builder"""
from app.application.services.graph_builder import (
    GraphBuilder,
    JunctionInfo,
    LinkInfo,
)

# Alias for any expected names
TrafficGraph = None  # Not in the actual module

__all__ = ["GraphBuilder", "JunctionInfo", "LinkInfo"]
