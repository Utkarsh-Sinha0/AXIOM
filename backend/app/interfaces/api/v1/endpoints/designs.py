"""
AXIOM Urban - Designs API Endpoint

Exposes the junction/road design catalog (support levels + driving-side applicability).
Additive/backward compatible: no existing endpoints are modified.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query

from app.application.services.design_catalog import get_design_catalog

router = APIRouter(tags=["designs"])

TrafficSideQuery = Literal["auto", "left", "right"]


def _resolve_traffic_side(country: str | None, traffic_side: TrafficSideQuery) -> str:
    if traffic_side in {"left", "right"}:
        return traffic_side
    # auto
    c = (country or "").strip().lower()
    if c in {"india", "in"}:
        return "left"
    return "right"


@router.get("/catalog")
async def get_design_catalog_endpoint(
    country: str | None = Query(default=None, description="Country name for filtering and reference context (e.g., India)"),
    traffic_side: TrafficSideQuery = Query(default="auto", description="Driving side filter: auto|left|right"),
    include_references: bool = Query(default=False, description="Include brief RAG/library references (best effort)"),
):
    """
    Return the design catalog with explicit support levels.

    Support levels:
    - SUMO_MUTABLE: true network/control mutation is implemented
    - PARAMETRIC_APPROX: approximated impact; clearly labeled
    - SVG_ONLY: visual concept only
    """
    resolved_side = _resolve_traffic_side(country, traffic_side)
    catalog = get_design_catalog()
    payload = catalog.list_designs(
        country=(country or ""),
        traffic_side=resolved_side,
        include_references=include_references,
    )
    return payload

