"""
Network SVG renderer for corridor and junction plan views.

Generates scale-consistent SVGs from OSM-derived corridor links.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

from geoalchemy2.shape import to_shape
from shapely.geometry import LineString, Point

from app.application.services.svg_generator import SVGGenerator, Style
from app.infrastructure.database.models.corridors import CorridorLink, CorridorJunction


@dataclass
class NetworkSvgResult:
    svg: str
    link_count: int
    width_m: float
    height_m: float
    scale: float


def _meters_per_deg(lat: float) -> tuple[float, float]:
    lat_rad = math.radians(lat)
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lon = 111_320.0 * max(0.2, math.cos(lat_rad))
    return meters_per_deg_lon, meters_per_deg_lat


def _coords_to_xy(
    coords: Sequence[tuple[float, float]],
    center_lat: float,
    center_lon: float,
) -> list[tuple[float, float]]:
    meters_per_deg_lon, meters_per_deg_lat = _meters_per_deg(center_lat)
    points = []
    for lon, lat in coords:
        x = (lon - center_lon) * meters_per_deg_lon
        y = (lat - center_lat) * meters_per_deg_lat
        points.append((x, y))
    return points


def _build_svg(
    lines: list[list[tuple[float, float]]],
    center_lat: float,
    center_lon: float,
    width: int,
    height: int,
    title: str | None = None,
    highlight_point: tuple[float, float] | None = None,
) -> NetworkSvgResult | None:
    if not lines:
        return None

    all_points = [pt for line in lines for pt in line]
    xs = [p[0] for p in all_points]
    ys = [p[1] for p in all_points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    width_m = max(1.0, max_x - min_x)
    height_m = max(1.0, max_y - min_y)

    margin = 70
    scale = min(
        (width - 2 * margin) / width_m,
        (height - 2 * margin) / height_m,
    )

    svg = SVGGenerator(width=width, height=height, background="#F7F7FA", margin=margin, scale=scale)

    road_style = Style(stroke="#4B5563", stroke_width=2.2, fill="none")
    for line in lines:
        svg.add_polyline(line, style=road_style)

    if highlight_point:
        svg.add_circle(highlight_point[0], highlight_point[1], r=4, style=Style(stroke="#1D4ED8", fill="#3B82F6", stroke_width=1))
        svg.add_text(highlight_point[0], highlight_point[1] - 8, "Selected junction", style=Style(stroke="#1F2937", font_size=10))

    if title:
        svg.add_text(0, (height / (2 * scale)) - 20, title, style=Style(stroke="#111827", font_size=12))

    # Scale bar (choose a nice round length)
    scale_target = max(50.0, min(300.0, width_m * 0.25))
    if scale_target > 200:
        scale_len = 200
    elif scale_target > 100:
        scale_len = 100
    else:
        scale_len = 50

    bar_y = -(height / (2 * scale)) + 25
    bar_x_start = -(width / (2 * scale)) + 40
    bar_x_end = bar_x_start + scale_len
    svg.add_line(bar_x_start, bar_y, bar_x_end, bar_y, style=Style(stroke="#111827", stroke_width=2))
    svg.add_text((bar_x_start + bar_x_end) / 2, bar_y - 8, f"{scale_len:.0f} m", style=Style(stroke="#111827", font_size=10))

    return NetworkSvgResult(
        svg=svg.render(),
        link_count=len(lines),
        width_m=width_m,
        height_m=height_m,
        scale=scale,
    )


def render_corridor_svg(
    links: Iterable[CorridorLink],
    center_lat: float,
    center_lon: float,
    width: int = 1100,
    height: int = 760,
) -> NetworkSvgResult | None:
    lines: list[list[tuple[float, float]]] = []
    for link in links:
        try:
            geom = to_shape(link.path)
        except Exception:
            continue
        if not isinstance(geom, LineString):
            continue
        coords = [(float(x), float(y)) for x, y in geom.coords]
        if len(coords) < 2:
            continue
        lines.append(_coords_to_xy(coords, center_lat, center_lon))

    return _build_svg(
        lines=lines,
        center_lat=center_lat,
        center_lon=center_lon,
        width=width,
        height=height,
        title="Corridor network (OSM-aligned)",
        highlight_point=None,
    )


def render_junction_svg(
    junction: CorridorJunction,
    links: Iterable[CorridorLink],
    radius_m: float = 200.0,
    width: int = 1000,
    height: int = 700,
) -> NetworkSvgResult | None:
    collected = collect_junction_polylines(junction=junction, links=links, radius_m=radius_m)
    if not collected:
        return None
    lines, center_lat, center_lon = collected

    return _build_svg(
        lines=lines,
        center_lat=center_lat,
        center_lon=center_lon,
        width=width,
        height=height,
        title="Existing geometry (OSM)",
        highlight_point=(0.0, 0.0),
    )


def collect_junction_polylines(
    *,
    junction: CorridorJunction,
    links: Iterable[CorridorLink],
    radius_m: float = 200.0,
) -> tuple[list[list[tuple[float, float]]], float, float] | None:
    """
    Collect OSM-aligned corridor polylines in a local XY frame centered at the junction.

    Returns (lines_xy_m, center_lat, center_lon).
    """
    try:
        junction_geom = to_shape(junction.location)
    except Exception:
        return None

    if not isinstance(junction_geom, Point):
        return None

    center_lat = float(junction_geom.y)
    center_lon = float(junction_geom.x)
    meters_per_deg_lon, meters_per_deg_lat = _meters_per_deg(center_lat)

    # Build lines within radius
    lines: list[list[tuple[float, float]]] = []
    for link in links:
        try:
            geom = to_shape(link.path)
        except Exception:
            continue
        if not isinstance(geom, LineString):
            continue
        coords = [(float(x), float(y)) for x, y in geom.coords]
        if len(coords) < 2:
            continue

        # Quick bounding filter using degrees
        minx, miny, maxx, maxy = geom.bounds
        if (
            abs(minx - center_lon) * meters_per_deg_lon > radius_m
            and abs(maxx - center_lon) * meters_per_deg_lon > radius_m
            and abs(miny - center_lat) * meters_per_deg_lat > radius_m
            and abs(maxy - center_lat) * meters_per_deg_lat > radius_m
        ):
            continue

        xy = _coords_to_xy(coords, center_lat, center_lon)
        if not any((x ** 2 + y ** 2) ** 0.5 <= radius_m for x, y in xy):
            continue
        lines.append(xy)

    if not lines:
        return None
    return lines, center_lat, center_lon
