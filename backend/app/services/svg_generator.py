"""Compatibility re-export for app.services.svg_generator"""
from app.application.services.svg_generator import (
    SVGGenerator,
    JunctionDiagram,
)

__all__ = ["SVGGenerator", "JunctionDiagram"]
