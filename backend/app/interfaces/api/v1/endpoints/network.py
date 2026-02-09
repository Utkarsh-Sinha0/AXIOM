"""
AXIOM Urban - Network Preview Endpoints

Provides pre-run network preview for link/junction selection and override input.
"""

from collections import Counter
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.application.services.osm_parser import OSMParser
from app.infrastructure.external.osm_client import OSMClient
from app.models.road_types import road_types_for_environment

router = APIRouter()


class RoadClassFiltersPayload(BaseModel):
    classes: list[str] = Field(default_factory=list)
    include_service_roads: bool = True


class NetworkPreviewRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radius_m: int = Field(500, ge=50, le=1500)
    road_type: str | None = Field(default=None)
    road_class_filters: RoadClassFiltersPayload | None = Field(default=None)


class NetworkPreviewResponse(BaseModel):
    link_count: int
    junction_count: int
    road_classes: list[dict[str, Any]]
    links: list[dict[str, Any]]
    junctions: list[dict[str, Any]]


@router.post("/preview", response_model=NetworkPreviewResponse)
async def preview_network(request: NetworkPreviewRequest) -> NetworkPreviewResponse:
    """
    Preview links/junctions/classes for a location before running full analysis.

    Intended for UI selection of include/exclude overrides.
    """
    osm_client = OSMClient()
    parser = OSMParser()
    try:
        road_types = road_types_for_environment(request.road_type)
        raw = await osm_client.fetch_highways(
            lat=request.lat,
            lon=request.lon,
            radius_m=request.radius_m,
            road_types=road_types,
        )
        parsed = parser.parse(raw)

        class_filter = {item.lower() for item in (request.road_class_filters.classes if request.road_class_filters else [])}
        include_service = request.road_class_filters.include_service_roads if request.road_class_filters else True

        filtered_ways = []
        for way in parsed.highway_ways:
            highway_type = (way.highway_type or "").lower()
            if class_filter and highway_type not in class_filter:
                continue
            if not include_service and highway_type == "service":
                continue
            filtered_ways.append(way)

        links: list[dict[str, Any]] = []
        class_counter: Counter[str] = Counter()
        node_degree: Counter[int] = Counter()

        for way in filtered_ways[:800]:
            node_refs = list(way.node_refs or [])
            if len(node_refs) < 2:
                continue
            for node_id in node_refs:
                node_degree[node_id] += 1

            highway_type = way.highway_type or "unknown"
            class_counter[highway_type] += 1
            links.append({
                "link_id": way.id,
                "highway_type": highway_type,
                "name": way.name,
                "lane_count": way.lane_count,
                "is_oneway": way.is_oneway,
                "from_node_id": node_refs[0],
                "to_node_id": node_refs[-1],
            })

        junctions: list[dict[str, Any]] = []
        for node_id, degree in node_degree.items():
            node = parsed.nodes.get(node_id)
            if not node:
                continue
            if degree < 3 and not node.is_traffic_signal:
                continue
            junctions.append({
                "junction_id": node_id,
                "lat": node.lat,
                "lon": node.lon,
                "degree": degree,
                "control_type": "signal" if node.is_traffic_signal else "unsignalized",
            })

        road_classes = [
            {"class": highway_type, "count": count}
            for highway_type, count in class_counter.most_common()
        ]

        return NetworkPreviewResponse(
            link_count=len(links),
            junction_count=len(junctions),
            road_classes=road_classes,
            links=links,
            junctions=junctions,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Network preview failed: {exc}")
    finally:
        await osm_client.close()
