"""
AXIOM Urban V4.0 - Cloverleaf Interchange Generator

Generates parametric SVG plan-view visualizations for full or partial
cloverleaf interchanges.

A cloverleaf provides free-flow turning between two grade-separated
freeways via loop ramps in each quadrant.

Key features:
- Full cloverleaf: 4 loop ramps (one per quadrant) — all turns are free-flow
- Partial cloverleaf: 2 loop ramps in diagonally opposite quadrants
- Loop ramps carry left-turn (LHT) or right-turn (RHT) traffic
- Merge / diverge areas with gore markings
- Grade-separated: two freeways cross at different levels

Typical metadata:
- levels = 2 (grade-separated)
- ramp_radius_m configurable (default 60 m)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from app.application.services.svg_generator import (
    SVGGenerator,
    Style,
    Point,
    RoadStyles,
)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass
class CloverleafConfig:
    """Configuration for cloverleaf interchange generation."""

    # Freeway dimensions
    freeway_width_m: float = 24.0  # kerb-to-kerb, each freeway

    # Loop ramp geometry
    ramp_radius_m: float = 60.0  # inner radius of loop ramp
    ramp_width_m: float = 8.0  # pavement width of each ramp

    # Approach lengths visible in the drawing
    approach_length_m: float = 150.0

    # Number of loop ramps (4 = full, 2 = partial cloverleaf)
    loop_count: int = 4

    # Features
    include_dimensions: bool = True

    # Visual settings
    scale: float = 1.0  # px per m
    canvas_width: int = 1200
    canvas_height: int = 1000


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------

@dataclass
class CloverleafResult:
    """Result from cloverleaf interchange generation."""

    success: bool
    svg: str
    config: CloverleafConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class CloverleafGenerator:
    """
    Generator for full / partial cloverleaf interchange layouts.

    Plan-view layout:

              │  freeway V  │
         ╭──╮│             │╭──╮
         │NW││             ││NE│
         ╰──╯│             │╰──╯
    ─────────┼─────────────┼─────────  freeway H
         ╭──╮│             │╭──╮
         │SW││             ││SE│
         ╰──╯│             │╰──╯
              │             │

    Each loop ramp is a quarter-circle arc connecting one freeway
    to the other.

    Usage:
        gen = CloverleafGenerator()
        result = gen.generate(loop_count=4, ramp_radius_m=60)
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: CloverleafConfig | None = None

    def generate(
        self,
        freeway_width_m: float = 24.0,
        ramp_radius_m: float = 60.0,
        loop_count: int = 4,
        include_dimensions: bool = True,
        record_primitives: bool = False,
        **kwargs: Any,
    ) -> CloverleafResult:
        """
        Generate a cloverleaf interchange SVG.

        Args:
            freeway_width_m: Kerb-to-kerb width of each freeway.
            ramp_radius_m: Inner radius of each loop ramp.
            loop_count: 4 for full cloverleaf, 2 for partial.
            include_dimensions: Render dimension annotations.
            record_primitives: Collect raw primitive data.
            **kwargs: Forwarded to CloverleafConfig.

        Returns:
            CloverleafResult with SVG string and metadata.
        """
        try:
            self.config = CloverleafConfig(
                freeway_width_m=freeway_width_m,
                ramp_radius_m=ramp_radius_m,
                loop_count=max(2, min(4, loop_count)),
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(CloverleafConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#D6DED0",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            # Draw back-to-front
            self._draw_loop_ramps()
            self._draw_freeway_h()
            self._draw_freeway_v()
            self._draw_gore_areas()
            self._draw_merge_diverge_marks()
            self._draw_lane_markings_h()
            self._draw_lane_markings_v()

            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            return CloverleafResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "Cloverleaf Interchange",
                    "loops": cfg.loop_count,
                    "ramp_radius_m": cfg.ramp_radius_m,
                    "freeway_width_m": cfg.freeway_width_m,
                    "levels": 2,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return CloverleafResult(
                success=False,
                svg="",
                config=self.config or CloverleafConfig(),
                error=str(exc),
            )

    # -- geometry helpers -------------------------------------------------

    def _half_fw(self) -> float:
        """Half freeway width."""
        return self.config.freeway_width_m / 2

    def _extent(self) -> float:
        """Total visible arm length from the centre."""
        cfg = self.config
        return cfg.freeway_width_m / 2 + cfg.ramp_radius_m * 2 + cfg.approach_length_m

    def _active_quadrants(self) -> list[str]:
        """Return active quadrant labels depending on loop_count."""
        if self.config.loop_count >= 4:
            return ["NE", "NW", "SE", "SW"]
        # Partial cloverleaf: two diagonally opposite quadrants
        return ["NE", "SW"]

    # -- drawing methods --------------------------------------------------

    def _draw_freeway_h(self) -> None:
        """Draw the horizontal freeway (east-west)."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("freeway_h")

        half_w = self._half_fw()
        ext = self._extent()

        # Pavement
        svg.add_rect(-ext, -half_w, ext * 2, half_w * 2, style=RoadStyles.ASPHALT)

        # Edge lines
        svg.add_line(-ext, half_w, ext, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-ext, -half_w, ext, -half_w, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_freeway_v(self) -> None:
        """Draw the vertical freeway (north-south) — treated as overpass."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("freeway_v")

        half_w = self._half_fw()
        ext = self._extent()

        # Shadow for overpass effect
        svg.add_rect(
            -half_w + 4, -ext - 4,
            half_w * 2, ext * 2,
            style=Style(fill="#999999", stroke="none", opacity=0.25),
        )

        # Pavement (overpass)
        svg.add_rect(-half_w, -ext, half_w * 2, ext * 2,
                     style=Style(fill="#555555", stroke="#333333", stroke_width=2))

        # Edge lines
        svg.add_line(-half_w, -ext, -half_w, ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_w, -ext, half_w, ext, style=RoadStyles.EDGE_LINE)

        # Overpass label at centre
        svg.add_text(0, 0, "OVERPASS", Style(stroke="#FFFFFF", font_size=10))

        svg.end_group()

    def _draw_lane_markings_h(self) -> None:
        """Lane markings on the horizontal freeway."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lanes_h")

        half_w = self._half_fw()
        ext = self._extent()
        lane_w = cfg.freeway_width_m / 6  # approximate 6-lane freeway (3+3)

        # Centre line (yellow)
        svg.add_line(-ext, 0, ext, 0, style=RoadStyles.CENTER_LINE)

        # Lane lines per direction
        for direction in [1, -1]:
            for lane in range(1, 3):
                y = direction * lane * lane_w
                svg.add_line(-ext, y, ext, y, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_lane_markings_v(self) -> None:
        """Lane markings on the vertical (overpass) freeway."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lanes_v")

        half_w = self._half_fw()
        ext = self._extent()
        lane_w = cfg.freeway_width_m / 6

        # Centre line (yellow)
        svg.add_line(0, -ext, 0, ext, style=RoadStyles.CENTER_LINE)

        # Lane lines
        for direction in [1, -1]:
            for lane in range(1, 3):
                x = direction * lane * lane_w
                svg.add_line(x, -ext, x, ext, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_loop_ramps(self) -> None:
        """Draw quarter-circle loop ramps in active quadrants."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("loop_ramps")

        half_fw = self._half_fw()
        r_inner = cfg.ramp_radius_m
        r_outer = cfg.ramp_radius_m + cfg.ramp_width_m

        ramp_fill = Style(fill="#7A7A6E", stroke="#555555", stroke_width=1.2)
        ramp_edge = Style(stroke="#FFFFFF", stroke_width=1.0, fill="none")

        # Quadrant definitions:
        #   (centre_x, centre_y, arc_start_deg, arc_end_deg)
        # Loop ramp centre is offset from the freeway crossing
        # to abut the freeway edges.
        quadrant_map: dict[str, tuple[float, float, float, float]] = {
            "NE": (half_fw, half_fw, 90, 180),
            "NW": (-half_fw, half_fw, 0, 90),
            "SW": (-half_fw, -half_fw, 270, 360),
            "SE": (half_fw, -half_fw, 180, 270),
        }

        for quad in self._active_quadrants():
            cx, cy, start_deg, end_deg = quadrant_map[quad]

            # Draw filled loop ramp as two concentric arcs + closing lines
            # Outer arc
            self._draw_filled_arc_band(cx, cy, r_inner, r_outer, start_deg, end_deg, ramp_fill)

            # Edge markings along inner and outer edges
            svg.add_arc(cx, cy, r_inner, start_deg, end_deg, style=ramp_edge)
            svg.add_arc(cx, cy, r_outer, start_deg, end_deg, style=ramp_edge)

            # Ramp centreline (dashed)
            r_mid = (r_inner + r_outer) / 2
            svg.add_arc(cx, cy, r_mid, start_deg, end_deg,
                        style=Style(stroke="#FFFFFF", stroke_width=1,
                                    stroke_dasharray="8,6", fill="none"))

        svg.end_group()

    def _draw_filled_arc_band(
        self,
        cx: float,
        cy: float,
        r_inner: float,
        r_outer: float,
        start_deg: float,
        end_deg: float,
        style: Style,
    ) -> None:
        """
        Draw a filled annular sector (arc band) using a closed polygon
        approximation.  This is used for the loop-ramp pavement surface.
        """
        svg = self.svg
        steps = 24  # segments per quarter-circle — smooth enough
        points: list[tuple[float, float]] = []

        # Outer arc (forward)
        for i in range(steps + 1):
            angle = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            x = cx + r_outer * math.cos(angle)
            y = cy + r_outer * math.sin(angle)
            points.append((x, y))

        # Inner arc (reverse)
        for i in range(steps, -1, -1):
            angle = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            x = cx + r_inner * math.cos(angle)
            y = cy + r_inner * math.sin(angle)
            points.append((x, y))

        svg.add_polyline(points, style=style, closed=True)

    def _draw_gore_areas(self) -> None:
        """Draw gore (nose) markings where ramps diverge / merge."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("gore_areas")

        half_fw = self._half_fw()
        r_outer = cfg.ramp_radius_m + cfg.ramp_width_m
        gore_style = Style(fill="#BBCC99", stroke="#889966", stroke_width=0.8)

        # Each quadrant has two gore points: diverge and merge.
        # Simplified as small triangles at the ramp-freeway junctions.
        quadrant_anchors: dict[str, list[tuple[float, float, float]]] = {
            # (tip_x, tip_y, rotation_deg)
            "NE": [
                (half_fw + cfg.ramp_width_m + 2, half_fw, 0),
                (half_fw, half_fw + cfg.ramp_width_m + 2, 90),
            ],
            "NW": [
                (-half_fw - cfg.ramp_width_m - 2, half_fw, 180),
                (-half_fw, half_fw + cfg.ramp_width_m + 2, 90),
            ],
            "SW": [
                (-half_fw - cfg.ramp_width_m - 2, -half_fw, 180),
                (-half_fw, -half_fw - cfg.ramp_width_m - 2, 270),
            ],
            "SE": [
                (half_fw + cfg.ramp_width_m + 2, -half_fw, 0),
                (half_fw, -half_fw - cfg.ramp_width_m - 2, 270),
            ],
        }

        gore_size = 10  # triangle leg length

        for quad in self._active_quadrants():
            for tx, ty, rot in quadrant_anchors[quad]:
                rad = math.radians(rot)
                p1 = (tx, ty)
                p2 = (tx + gore_size * math.cos(rad + 0.4),
                      ty + gore_size * math.sin(rad + 0.4))
                p3 = (tx + gore_size * math.cos(rad - 0.4),
                      ty + gore_size * math.sin(rad - 0.4))
                svg.add_polyline([p1, p2, p3], style=gore_style, closed=True)

        svg.end_group()

    def _draw_merge_diverge_marks(self) -> None:
        """Draw arrows indicating merge and diverge movements."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("merge_diverge")

        half_fw = self._half_fw()
        r_mid = cfg.ramp_radius_m + cfg.ramp_width_m / 2
        arrow_style = Style(stroke="#CCCCCC", stroke_width=1.4)

        # Place small directional arrows midway along each loop ramp
        quadrant_mid_angles: dict[str, tuple[float, float, float]] = {
            # (cx, cy, mid_angle_deg)
            "NE": (half_fw, half_fw, 135),
            "NW": (-half_fw, half_fw, 45),
            "SW": (-half_fw, -half_fw, 315),
            "SE": (half_fw, -half_fw, 225),
        }

        for quad in self._active_quadrants():
            cx, cy, mid_deg = quadrant_mid_angles[quad]
            mid_rad = math.radians(mid_deg)
            mx = cx + r_mid * math.cos(mid_rad)
            my = cy + r_mid * math.sin(mid_rad)

            # Tangent direction (perpendicular to radial, clockwise)
            tang_deg = mid_deg - 90
            tang_rad = math.radians(tang_deg)
            dx = 8 * math.cos(tang_rad)
            dy = 8 * math.sin(tang_rad)

            svg.add_arrow(mx - dx, my - dy, mx + dx, my + dy,
                          head_size=5, style=arrow_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations for key measurements."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_fw = self._half_fw()
        ext = self._extent()

        # Freeway width (horizontal)
        svg.add_dimension(
            -ext + 10, -half_fw,
            -ext + 10, half_fw,
            f"FW: {cfg.freeway_width_m}m",
            offset=12,
        )

        # Freeway width (vertical)
        svg.add_dimension(
            -half_fw, ext - 10,
            half_fw, ext - 10,
            f"{cfg.freeway_width_m}m",
            offset=12,
        )

        # Loop ramp radius (show on NE quadrant if active, else first active)
        active = self._active_quadrants()
        if "NE" in active:
            rcx, rcy = half_fw, half_fw
        else:
            rcx, rcy = -half_fw, -half_fw  # SW

        r_mid = cfg.ramp_radius_m + cfg.ramp_width_m / 2
        angle45 = math.radians(135 if "NE" in active else 315)
        rx = rcx + r_mid * math.cos(angle45)
        ry = rcy + r_mid * math.sin(angle45)
        svg.add_dimension(
            rcx, rcy, rx, ry,
            f"R={cfg.ramp_radius_m}m",
            offset=8,
        )

        # Ramp width callout
        svg.add_text(
            ext - 40, -ext + 30,
            f"Ramp width: {cfg.ramp_width_m}m",
            Style(stroke="#555555", font_size=9),
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, compass, scale bar, and legend."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        ext = self._extent()
        variant = "FULL" if cfg.loop_count >= 4 else "PARTIAL"

        # Title
        svg.add_text(
            0, ext - 20,
            f"{variant} CLOVERLEAF INTERCHANGE",
            Style(stroke="#333333", font_size=14),
        )
        svg.add_text(
            0, ext - 35,
            f"{cfg.loop_count} loop ramps  |  Ramp radius {cfg.ramp_radius_m}m  |  2 levels",
            Style(stroke="#666666", font_size=9),
        )

        # Direction labels on freeways
        label_style = Style(stroke="#FFFFFF", font_size=9)
        svg.add_text(ext - 30, 5, "E \u2192", label_style)
        svg.add_text(-ext + 30, 5, "\u2190 W", label_style)
        svg.add_text(5, ext - 55, "N \u2191", Style(stroke="#333333", font_size=9))
        svg.add_text(5, -ext + 45, "\u2193 S", Style(stroke="#333333", font_size=9))

        # Compass + scale bar
        svg.add_compass(ext - 40, ext - 50, size=20)
        svg.add_scale_bar(-ext + 20, -ext + 25, length_m=50)

        # Legend
        legend_x = -ext + 20
        legend_y = ext - 55
        svg.add_text(legend_x, legend_y,
                     f"Loops: {cfg.loop_count}",
                     Style(stroke="#333333", font_size=9, text_anchor="start"))
        svg.add_text(legend_x, legend_y - 12,
                     f"Freeway: {cfg.freeway_width_m}m  |  Ramp: {cfg.ramp_width_m}m",
                     Style(stroke="#333333", font_size=9, text_anchor="start"))

        svg.end_group()
