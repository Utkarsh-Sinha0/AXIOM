"""Compatibility re-export for app.services.osm_parser"""
from app.application.services.osm_parser import (
    OSMParser,
    OSMNode,
    OSMWay,
    ParsedOSMData,
)

__all__ = ["OSMParser", "OSMNode", "OSMWay", "ParsedOSMData"]
