"""
AXIOM Urban V2.0 - Echelon (Offset) Roundabout Generator

Generates SVG visualizations for echelon / offset roundabout designs.
An echelon roundabout consists of two roundabouts of different sizes,
offset from each other along the main corridor and connected by a short
link.  The primary (larger) roundabout handles the heavier movement,
while the secondary (smaller) roundabout serves the lighter side road
or slip movement.
"""

import math
from dataclasses import dataclass, field
from typing import Any

from app.application.services.svg_generator import (
    SVGGenerator,
    Style,
    Point,
    RoadStyles,
)


@dataclass
class EchelonConfig:
    """Configuration for Echelon Roundabout generation."""

    # Roundabout geometry
    primary_radius_m: float = 22.0       # Inner radius of primary roundabout
    secondary_radius_m: float = 16.0     # Inner radius of secondary roundabout
    offset_m: float = 35.0               # Centre-to-centre offset perpendicular to main road
    circulating_width_m: float = 7.0     # Width of circulating roadway
    approach_length_m: float = 80.0      # Length of approach arms
    approach_width_m: float = 8.0        # Width of each approach road

    # Visual settings
    include_dimensions: bool = True
    scale: float = 2.0
    canvas_width: int = 1100
    canvas_height: int = 800

    # Driving side
    traffic_side: str = "left"  # "left" (clockwise) or "right" (counter-clockwise)


@dataclass
class EchelonResult:
    """Result from Echelon Roundabout generation."""

    success: bool
    svg: str
    config: EchelonConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class EchelonGenerator:
    """
    Generator for Echelon (Offset) Roundabout layouts.

    Two roundabouts of different sizes are placed at an offset from each
    other, connected by a short link road.  The arrangement allows each
    roundabout to serve a subset of the turning movements, reducing delay
    and improving capacity compared to a single large roundabout at a
    complex intersection.

    Key features:
    - Primary roundabout (larger) for major through and turning traffic
    - Secondary roundabout (smaller) for minor side-road traffic
    - Staggered placement reduces the footprint vs. a single large roundabout
    - Separate splitter islands on every approach

    Usage:
        gen = EchelonGenerator()
        result = gen.generate()
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: EchelonConfig | None = None

    def generate(
        self,
        primary_radius_m: float = 22.0,
        secondary_radius_m: float = 16.0,
        offset_m: float = 35.0,
        circulating_width_m: float = 7.0,
        approach_length_m: float = 80.0,
        approach_width_m: float = 8.0,
        include_dimensions: bool = True,
        traffic_side: str = "left",
        record_primitives: bool = False,
        **kwargs,
    ) -> EchelonResult:
        """Generate an Echelon Roundabout layout SVG."""
        try:
            self.config = EchelonConfig(
                primary_radius_m=primary_radius_m,
                secondary_radius_m=secondary_radius_m,
                offset_m=offset_m,
                circulating_width_m=circulating_width_m,
                approach_length_m=approach_length_m,
                approach_width_m=approach_width_m,
                include_dimensions=include_dimensions,
                traffic_side=(traffic_side if traffic_side in {"left", "right"} else "left"),
                **{k: v for k, v in kwargs.items() if hasattr(EchelonConfig, k)},
            )

            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#D4E4D4",
                scale=self.config.scale,
                record_primitives=record_primitives,
            )

            self._draw_link_road()
            self._draw_roundabouts()
            self._draw_approaches()
            self._draw_splitter_islands()
            self._draw_lane_markings()
            self._draw_circulation_arrows()

            if self.config.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            return EchelonResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "Echelon Roundabout",
                    "roundabout_count": 2,
                    "primary_radius_m": primary_radius_m,
                    "secondary_radius_m": secondary_radius_m,
                    "traffic_side": self.config.traffic_side,
                    "primary_outer_radius_m": primary_radius_m + circulating_width_m,
                    "secondary_outer_radius_m": secondary_radius_m + circulating_width_m,
                    "primitives": primitives,
                },
            )

        except Exception as exc:
            return EchelonResult(
                success=False,
                svg="",
                config=self.config or EchelonConfig(),
                error=str(exc),
            )

    # ------------------------------------------------------------------
    # Geometry helpers
    # ------------------------------------------------------------------

    def _centres(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """Return centres of (primary, secondary) roundabouts.

        The primary roundabout sits at the left, the secondary is offset
        to the right and slightly upward.
        """
        cfg = self.config
        p_outer = cfg.primary_radius_m + cfg.circulating_width_m
        s_outer = cfg.secondary_radius_m + cfg.circulating_width_m

        # Place primary at left, secondary at right-upper
        gap = cfg.offset_m
        px, py = -gap * 0.5, -cfg.offset_m * 0.25
        sx, sy = gap * 0.7, cfg.offset_m * 0.35
        return (px, py), (sx, sy)

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_link_road(self) -> None:
        """Draw the link road connecting the two roundabouts."""
        cfg = self.config
        svg = self.svg
        (px, py), (sx, sy) = self._centres()
        p_outer = cfg.primary_radius_m + cfg.circulating_width_m
        s_outer = cfg.secondary_radius_m + cfg.circulating_width_m
        half_w = cfg.approach_width_m / 2.0

        svg.begin_group("link_road")

        # Direction vector from primary to secondary
        dx = sx - px
        dy = sy - py
        length = math.hypot(dx, dy)
        if length < 1e-6:
            svg.end_group()
            return
        ux, uy = dx / length, dy / length
        # Perpendicular
        nx, ny = -uy, ux

        # Points at outer edges of each roundabout along the link line
        p_start_x = px + p_outer * ux
        p_start_y = py + p_outer * uy
        s_end_x = sx - s_outer * ux
        s_end_y = sy - s_outer * uy

        pts = [
            (p_start_x + half_w * nx, p_start_y + half_w * ny),
            (s_end_x + half_w * nx, s_end_y + half_w * ny),
            (s_end_x - half_w * nx, s_end_y - half_w * ny),
            (p_start_x - half_w * nx, p_start_y - half_w * ny),
        ]
        svg.add_polyline(pts, style=RoadStyles.PAVEMENT, closed=True)

        # Edge lines
        svg.add_line(
            p_start_x + half_w * nx, p_start_y + half_w * ny,
            s_end_x + half_w * nx, s_end_y + half_w * ny,
            style=RoadStyles.EDGE_LINE,
        )
        svg.add_line(
            p_start_x - half_w * nx, p_start_y - half_w * ny,
            s_end_x - half_w * nx, s_end_y - half_w * ny,
            style=RoadStyles.EDGE_LINE,
        )

        # Center line
        svg.add_line(p_start_x, p_start_y, s_end_x, s_end_y, style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_roundabouts(self) -> None:
        """Draw both roundabout circles."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("roundabouts")

        for (cx, cy), inner_r, label in [
            (self._centres()[0], cfg.primary_radius_m, "P"),
            (self._centres()[1], cfg.secondary_radius_m, "S"),
        ]:
            outer_r = inner_r + cfg.circulating_width_m

            # Outer circulatory pavement
            svg.add_circle(cx, cy, outer_r, style=RoadStyles.PAVEMENT)

            # Inner island
            svg.add_circle(
                cx, cy, inner_r,
                style=Style(fill="#448844", stroke="#336633", stroke_width=2),
            )

            # Decorative ring
            svg.add_circle(
                cx, cy, inner_r - 3,
                style=Style(fill="#66AA66", stroke="none"),
            )

            # Centre dot
            svg.add_circle(cx, cy, 1.5, style=Style(fill="#333333", stroke="none"))

        svg.end_group()

    def _draw_approaches(self) -> None:
        """Draw approach arms for each roundabout."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.approach_width_m / 2.0

        svg.begin_group("approaches")

        (px, py), (sx, sy) = self._centres()
        p_outer = cfg.primary_radius_m + cfg.circulating_width_m
        s_outer = cfg.secondary_radius_m + cfg.circulating_width_m

        # Link direction (to avoid doubling arms toward each other)
        link_angle = math.degrees(math.atan2(sy - py, sx - px))

        # Primary roundabout: 4 arms excluding the link direction
        primary_arm_angles = self._arm_angles_excluding(link_angle, count=3)
        # Secondary roundabout: 3 arms excluding the back-link direction
        secondary_arm_angles = self._arm_angles_excluding(link_angle + 180, count=3)

        for cx, cy, outer_r, angles in [
            (px, py, p_outer, primary_arm_angles),
            (sx, sy, s_outer, secondary_arm_angles),
        ]:
            for angle in angles:
                a = math.radians(angle)
                x0 = cx + (outer_r + 2) * math.cos(a)
                y0 = cy + (outer_r + 2) * math.sin(a)
                x1 = cx + (outer_r + cfg.approach_length_m) * math.cos(a)
                y1 = cy + (outer_r + cfg.approach_length_m) * math.sin(a)

                p = a + math.pi / 2.0
                dx = half_w * math.cos(p)
                dy = half_w * math.sin(p)

                pts = [
                    (x0 + dx, y0 + dy),
                    (x1 + dx, y1 + dy),
                    (x1 - dx, y1 - dy),
                    (x0 - dx, y0 - dy),
                ]
                svg.add_polyline(pts, style=RoadStyles.PAVEMENT, closed=True)

                # Edge lines
                svg.add_line(x0 + dx, y0 + dy, x1 + dx, y1 + dy, style=RoadStyles.EDGE_LINE)
                svg.add_line(x0 - dx, y0 - dy, x1 - dx, y1 - dy, style=RoadStyles.EDGE_LINE)

                # Center line
                svg.add_line(x0, y0, x1, y1, style=RoadStyles.CENTER_LINE)

        svg.end_group()

    @staticmethod
    def _arm_angles_excluding(exclude_deg: float, count: int = 3) -> list[float]:
        """Generate evenly-spaced arm angles, skipping the sector closest to *exclude_deg*."""
        candidates: list[float] = []
        # Try 8 evenly spaced angles; keep the *count* furthest from exclude_deg
        for i in range(8):
            a = i * 45.0
            diff = abs(((a - exclude_deg) + 180) % 360 - 180)
            candidates.append((diff, a))
        candidates.sort(reverse=True)
        return [a for _, a in candidates[:count]]

    def _draw_splitter_islands(self) -> None:
        """Draw teardrop splitter islands on each approach."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("splitters")

        (px, py), (sx, sy) = self._centres()
        p_outer = cfg.primary_radius_m + cfg.circulating_width_m
        s_outer = cfg.secondary_radius_m + cfg.circulating_width_m
        link_angle = math.degrees(math.atan2(sy - py, sx - px))

        primary_arms = self._arm_angles_excluding(link_angle, count=3)
        secondary_arms = self._arm_angles_excluding(link_angle + 180, count=3)

        island_len = 10.0
        island_hw = 1.6

        for cx, cy, outer_r, angles in [
            (px, py, p_outer, primary_arms),
            (sx, sy, s_outer, secondary_arms),
        ]:
            for angle in angles:
                a = math.radians(angle)
                start_r = outer_r + 4
                end_r = start_r + island_len

                x0 = cx + start_r * math.cos(a)
                y0 = cy + start_r * math.sin(a)
                x1 = cx + end_r * math.cos(a)
                y1 = cy + end_r * math.sin(a)

                p = a + math.pi / 2.0
                dx = island_hw * math.cos(p)
                dy = island_hw * math.sin(p)

                pts = [
                    (x0, y0),
                    (x1 + dx, y1 + dy),
                    (x1 - dx, y1 - dy),
                ]
                svg.add_polyline(pts, style=RoadStyles.ISLAND, closed=True)

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw yield lines at roundabout entries."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("yield_lines")

        (px, py), (sx, sy) = self._centres()
        p_outer = cfg.primary_radius_m + cfg.circulating_width_m
        s_outer = cfg.secondary_radius_m + cfg.circulating_width_m
        link_angle = math.degrees(math.atan2(sy - py, sx - px))

        # Include link entry angles as well
        primary_entries = self._arm_angles_excluding(link_angle, count=3) + [link_angle + 180]
        secondary_entries = self._arm_angles_excluding(link_angle + 180, count=3) + [link_angle]

        yield_style = Style(stroke="#FFFFFF", stroke_width=2.5, stroke_dasharray="5,5", fill="none")

        for cx, cy, outer_r, angles in [
            (px, py, p_outer, primary_entries),
            (sx, sy, s_outer, secondary_entries),
        ]:
            for angle in angles:
                a = math.radians(angle)
                per = a + math.pi / 2.0
                x = cx + (outer_r + 2) * math.cos(a)
                y = cy + (outer_r + 2) * math.sin(a)
                hw = cfg.approach_width_m / 2.0

                x1 = x + hw * math.cos(per)
                y1 = y + hw * math.sin(per)
                x2 = x - hw * math.cos(per)
                y2 = y - hw * math.sin(per)
                svg.add_line(x1, y1, x2, y2, style=yield_style)

        svg.end_group()

    def _draw_circulation_arrows(self) -> None:
        """Draw circulation arrows inside each roundabout."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("arrows")

        arrow_style = Style(stroke="#FFFFFF", stroke_width=1.5)

        for (cx, cy), inner_r in [
            (self._centres()[0], cfg.primary_radius_m),
            (self._centres()[1], cfg.secondary_radius_m),
        ]:
            r = inner_r + cfg.circulating_width_m * 0.55
            num = 6 if inner_r >= 20 else 5
            for i in range(num):
                ang = i * (360.0 / num) + 15.0
                a = math.radians(ang)
                x = cx + r * math.cos(a)
                y = cy + r * math.sin(a)

                dir_ang = ang - 90.0 if cfg.traffic_side == "left" else ang + 90.0
                d = math.radians(dir_ang)
                ax = x + 3.5 * math.cos(d)
                ay = y + 3.5 * math.sin(d)
                svg.add_arrow(x, y, ax, ay, head_size=3.5, style=arrow_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("dimensions")

        (px, py), (sx, sy) = self._centres()
        p_outer = cfg.primary_radius_m + cfg.circulating_width_m
        s_outer = cfg.secondary_radius_m + cfg.circulating_width_m

        # Primary inner radius
        svg.add_line(px, py, px + cfg.primary_radius_m, py, style=RoadStyles.DIMENSION)
        svg.add_text(
            px + cfg.primary_radius_m / 2, py + 3,
            f"R={cfg.primary_radius_m}m",
            Style(stroke="#0066CC", font_size=8),
        )

        # Primary outer radius
        svg.add_line(px, py, px - p_outer, py, style=RoadStyles.DIMENSION)
        svg.add_text(
            px - p_outer / 2, py - 4,
            f"R_out={p_outer}m",
            Style(stroke="#0066CC", font_size=7),
        )

        # Secondary inner radius
        svg.add_line(sx, sy, sx + cfg.secondary_radius_m, sy, style=RoadStyles.DIMENSION)
        svg.add_text(
            sx + cfg.secondary_radius_m / 2, sy + 3,
            f"R={cfg.secondary_radius_m}m",
            Style(stroke="#0066CC", font_size=8),
        )

        # Centre-to-centre distance
        c2c = math.hypot(sx - px, sy - py)
        svg.add_dimension(
            px, py - p_outer - 20,
            sx, sy - s_outer - 20,
            f"C-C: {c2c:.1f}m",
            offset=8,
        )

        # Offset annotation
        svg.add_dimension(
            px, py,
            px, sy,
            f"Offset Y: {abs(sy - py):.1f}m",
            offset=-(p_outer + 15),
        )

        # Circulating width label
        svg.add_text(
            px - p_outer - 10, py + p_outer,
            f"Circ. {cfg.circulating_width_m}m",
            Style(stroke="#0066CC", font_size=7),
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, labels, compass and scale bar."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("annotations")

        # Title
        svg.add_text(
            0,
            cfg.canvas_height / (2 * cfg.scale) - 15,
            "ECHELON ROUNDABOUT",
            Style(stroke="#0f172a", font_size=14),
        )

        circ_label = "CLOCKWISE (LHT)" if cfg.traffic_side == "left" else "CCW (RHT)"
        svg.add_text(
            0,
            cfg.canvas_height / (2 * cfg.scale) - 30,
            circ_label,
            Style(stroke="#475569", font_size=10),
        )

        # Roundabout labels
        (px, py), (sx, sy) = self._centres()
        svg.add_text(px, py, "PRIMARY", Style(stroke="#FFFFFF", font_size=9))
        svg.add_text(sx, sy, "SECONDARY", Style(stroke="#FFFFFF", font_size=8))

        # Compass
        svg.add_compass(
            cfg.canvas_width / (2 * cfg.scale) - 30,
            cfg.canvas_height / (2 * cfg.scale) - 50,
            size=18,
        )

        # Scale bar
        svg.add_scale_bar(
            -(cfg.canvas_width / (2 * cfg.scale)) + 20,
            -(cfg.canvas_height / (2 * cfg.scale)) + 20,
            length_m=20,
        )

        svg.end_group()
