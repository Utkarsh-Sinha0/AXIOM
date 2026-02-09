"""
AXIOM Urban V2.0 - Trumpet Interchange Generator

Generates SVG visualizations for Trumpet Interchange designs.
A trumpet interchange is a three-leg junction connecting a freeway to a
branching road with one loop ramp and two directional ramps, forming the
characteristic trumpet shape.  Suited for T-junctions where a freeway
terminates or splits.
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
class TrumpetConfig:
    """Configuration for Trumpet Interchange generation."""

    # Geometry
    freeway_width_m: float = 24.0        # Total freeway pavement width
    ramp_width_m: float = 8.0            # Single-lane ramp width
    loop_radius_m: float = 50.0          # Loop ramp radius
    directional_ramp_length_m: float = 200.0  # Length of each directional ramp
    approach_length_m: float = 150.0     # Approach roads extending outward

    # Visual settings
    include_dimensions: bool = True
    scale: float = 1.2
    canvas_width: int = 1100
    canvas_height: int = 800


@dataclass
class TrumpetResult:
    """Result from Trumpet Interchange generation."""

    success: bool
    svg: str
    config: TrumpetConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class TrumpetGenerator:
    """
    Generator for Trumpet Interchange layouts.

    A trumpet interchange consists of:
    - A through freeway (horizontal)
    - A branch road diverging at an angle
    - One loop ramp connecting the inner quadrant
    - Two directional ramps forming the bell of the trumpet

    Usage:
        gen = TrumpetGenerator()
        result = gen.generate()
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: TrumpetConfig | None = None

    def generate(
        self,
        freeway_width_m: float = 24.0,
        ramp_width_m: float = 8.0,
        loop_radius_m: float = 50.0,
        directional_ramp_length_m: float = 200.0,
        approach_length_m: float = 150.0,
        include_dimensions: bool = True,
        record_primitives: bool = False,
        **kwargs,
    ) -> TrumpetResult:
        """
        Generate a Trumpet Interchange layout SVG.

        Returns:
            TrumpetResult with SVG string and metadata
        """
        try:
            self.config = TrumpetConfig(
                freeway_width_m=freeway_width_m,
                ramp_width_m=ramp_width_m,
                loop_radius_m=loop_radius_m,
                directional_ramp_length_m=directional_ramp_length_m,
                approach_length_m=approach_length_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(TrumpetConfig, k)},
            )

            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#E8E8E8",
                scale=self.config.scale,
                record_primitives=record_primitives,
            )

            # Draw back-to-front
            self._draw_freeway()
            self._draw_branch_road()
            self._draw_loop_ramp()
            self._draw_directional_ramps()
            self._draw_merge_points()
            self._draw_lane_markings()

            if self.config.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            return TrumpetResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "Trumpet Interchange",
                    "levels": 2,
                    "ramp_count": 3,
                    "freeway_width_m": freeway_width_m,
                    "loop_radius_m": loop_radius_m,
                    "directional_ramp_length_m": directional_ramp_length_m,
                    "primitives": primitives,
                },
            )

        except Exception as exc:
            return TrumpetResult(
                success=False,
                svg="",
                config=self.config or TrumpetConfig(),
                error=str(exc),
            )

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_freeway(self) -> None:
        """Draw the main through freeway (horizontal)."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.freeway_width_m / 2.0
        total_len = cfg.approach_length_m + cfg.directional_ramp_length_m + 80

        svg.begin_group("freeway")

        # Pavement surface
        svg.add_rect(
            -total_len,
            -half_w,
            total_len * 2,
            cfg.freeway_width_m,
            style=RoadStyles.PAVEMENT,
        )

        # Edge lines
        svg.add_line(-total_len, half_w, total_len, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-total_len, -half_w, total_len, -half_w, style=RoadStyles.EDGE_LINE)

        # Center line (median)
        svg.add_line(-total_len, 0, total_len, 0, style=RoadStyles.CENTER_LINE)

        # Lane markings – two lanes each direction
        quarter = cfg.freeway_width_m / 4.0
        svg.add_line(-total_len, quarter, total_len, quarter, style=RoadStyles.LANE_LINE)
        svg.add_line(-total_len, -quarter, total_len, -quarter, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_branch_road(self) -> None:
        """Draw the branch road diverging at ~40° to upper-right."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.freeway_width_m / 2.0
        branch_angle = math.radians(40)
        branch_len = cfg.approach_length_m + 60

        svg.begin_group("branch_road")

        # Branch road starts at the right side of the junction
        origin_x = 30.0
        origin_y = 0.0

        cos_a = math.cos(branch_angle)
        sin_a = math.sin(branch_angle)

        # Perpendicular offset for road width
        perp_cos = math.cos(branch_angle + math.pi / 2)
        perp_sin = math.sin(branch_angle + math.pi / 2)

        hw = half_w * 0.6  # Branch road slightly narrower

        # Road polygon (quad)
        sx, sy = origin_x, origin_y
        ex, ey = origin_x + branch_len * cos_a, origin_y + branch_len * sin_a

        pts = [
            (sx + hw * perp_cos, sy + hw * perp_sin),
            (ex + hw * perp_cos, ey + hw * perp_sin),
            (ex - hw * perp_cos, ey - hw * perp_sin),
            (sx - hw * perp_cos, sy - hw * perp_sin),
        ]
        svg.add_polyline(pts, style=RoadStyles.PAVEMENT, closed=True)

        # Center line
        svg.add_line(sx, sy, ex, ey, style=RoadStyles.CENTER_LINE)

        # Edge lines
        svg.add_line(
            sx + hw * perp_cos, sy + hw * perp_sin,
            ex + hw * perp_cos, ey + hw * perp_sin,
            style=RoadStyles.EDGE_LINE,
        )
        svg.add_line(
            sx - hw * perp_cos, sy - hw * perp_sin,
            ex - hw * perp_cos, ey - hw * perp_sin,
            style=RoadStyles.EDGE_LINE,
        )

        svg.end_group()

    def _draw_loop_ramp(self) -> None:
        """Draw the loop ramp in the inner quadrant (lower-right)."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("loop_ramp")

        # The loop ramp connects the freeway (heading left) to the branch
        # road (heading up-right).  Its center sits below-right of the junction.
        loop_cx = 50.0
        loop_cy = -cfg.loop_radius_m + 5.0

        # Draw loop ramp pavement (270° arc)
        ramp_style = Style(
            stroke="#555555",
            stroke_width=cfg.ramp_width_m * cfg.scale,
            fill="none",
            stroke_linecap="round",
        )
        svg.add_arc(
            loop_cx,
            loop_cy,
            cfg.loop_radius_m,
            start_angle=90,
            end_angle=360,
            style=ramp_style,
        )

        # Inner edge (dashed white)
        inner_edge = Style(
            stroke="#FFFFFF",
            stroke_width=1.0,
            fill="none",
            stroke_dasharray="6,4",
        )
        svg.add_arc(
            loop_cx,
            loop_cy,
            cfg.loop_radius_m - cfg.ramp_width_m / 2.0,
            start_angle=95,
            end_angle=355,
            style=inner_edge,
        )

        # Outer edge
        svg.add_arc(
            loop_cx,
            loop_cy,
            cfg.loop_radius_m + cfg.ramp_width_m / 2.0,
            start_angle=95,
            end_angle=355,
            style=RoadStyles.EDGE_LINE,
        )

        svg.end_group()

    def _draw_directional_ramps(self) -> None:
        """Draw the two directional ramps forming the trumpet bell."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("directional_ramps")

        ramp_half = cfg.ramp_width_m / 2.0

        # --- Ramp A: curves from freeway (left) up to branch (upper-right) ---
        # Uses a gentle S-curve via polyline
        ramp_a_pts: list[tuple[float, float]] = []
        n_seg = 30
        for i in range(n_seg + 1):
            t = i / n_seg
            # Parametric S-curve
            x = -80.0 + t * (cfg.directional_ramp_length_m * 0.9)
            y = cfg.freeway_width_m / 2.0 + 5 + (t ** 1.4) * 100.0
            ramp_a_pts.append((x, y))

        ramp_style_a = Style(
            stroke="#555555",
            stroke_width=cfg.ramp_width_m * cfg.scale,
            fill="none",
            stroke_linecap="round",
        )
        svg.add_polyline(ramp_a_pts, style=ramp_style_a)

        # Ramp A edge markings
        for offset_sign in (-1, 1):
            edge_pts: list[tuple[float, float]] = []
            for i in range(n_seg + 1):
                t = i / n_seg
                x = -80.0 + t * (cfg.directional_ramp_length_m * 0.9)
                y = cfg.freeway_width_m / 2.0 + 5 + (t ** 1.4) * 100.0

                # Approximate normal
                if i < n_seg:
                    t2 = (i + 1) / n_seg
                    nx = -80.0 + t2 * (cfg.directional_ramp_length_m * 0.9)
                    ny = cfg.freeway_width_m / 2.0 + 5 + (t2 ** 1.4) * 100.0
                else:
                    t2 = (i - 1) / n_seg
                    nx = -80.0 + t2 * (cfg.directional_ramp_length_m * 0.9)
                    ny = cfg.freeway_width_m / 2.0 + 5 + (t2 ** 1.4) * 100.0
                    nx, ny = 2 * x - nx, 2 * y - ny

                dx, dy = nx - x, ny - y
                ln = math.hypot(dx, dy) or 1.0
                px, py = -dy / ln, dx / ln
                edge_pts.append((x + offset_sign * ramp_half * px, y + offset_sign * ramp_half * py))

            svg.add_polyline(edge_pts, style=RoadStyles.EDGE_LINE)

        # --- Ramp B: curves from branch (upper-right) down to freeway right ---
        ramp_b_pts: list[tuple[float, float]] = []
        for i in range(n_seg + 1):
            t = i / n_seg
            x = 60.0 + t * (cfg.directional_ramp_length_m * 0.7)
            y = -cfg.freeway_width_m / 2.0 - 5 - (1 - (1 - t) ** 1.6) * 80.0
            ramp_b_pts.append((x, y))

        ramp_style_b = Style(
            stroke="#555555",
            stroke_width=cfg.ramp_width_m * cfg.scale,
            fill="none",
            stroke_linecap="round",
        )
        svg.add_polyline(ramp_b_pts, style=ramp_style_b)

        # Ramp B edge markings
        for offset_sign in (-1, 1):
            edge_pts_b: list[tuple[float, float]] = []
            for i in range(n_seg + 1):
                t = i / n_seg
                x = 60.0 + t * (cfg.directional_ramp_length_m * 0.7)
                y = -cfg.freeway_width_m / 2.0 - 5 - (1 - (1 - t) ** 1.6) * 80.0

                if i < n_seg:
                    t2 = (i + 1) / n_seg
                    nx = 60.0 + t2 * (cfg.directional_ramp_length_m * 0.7)
                    ny = -cfg.freeway_width_m / 2.0 - 5 - (1 - (1 - t2) ** 1.6) * 80.0
                else:
                    t2 = (i - 1) / n_seg
                    nx = 60.0 + t2 * (cfg.directional_ramp_length_m * 0.7)
                    ny = -cfg.freeway_width_m / 2.0 - 5 - (1 - (1 - t2) ** 1.6) * 80.0
                    nx, ny = 2 * x - nx, 2 * y - ny

                dx, dy = nx - x, ny - y
                ln = math.hypot(dx, dy) or 1.0
                px, py = -dy / ln, dx / ln
                edge_pts_b.append((x + offset_sign * ramp_half * px, y + offset_sign * ramp_half * py))

            svg.add_polyline(edge_pts_b, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_merge_points(self) -> None:
        """Draw merge / diverge gore points."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("merge_points")

        gore_style = Style(
            stroke="#FF6600",
            stroke_width=2.5,
            fill="none",
            stroke_dasharray="4,4",
        )

        # Merge point on freeway – loop ramp merge (right side, southbound)
        svg.add_line(40, -cfg.freeway_width_m / 2.0, 60, -cfg.freeway_width_m / 2.0 - 10, style=gore_style)
        svg.add_circle(50, -cfg.freeway_width_m / 2.0 - 5, 3, style=Style(fill="#FF6600", stroke="none"))

        # Diverge point – directional ramp A (left, northbound)
        svg.add_line(-80, cfg.freeway_width_m / 2.0, -70, cfg.freeway_width_m / 2.0 + 8, style=gore_style)
        svg.add_circle(-75, cfg.freeway_width_m / 2.0 + 4, 3, style=Style(fill="#FF6600", stroke="none"))

        # Merge point – directional ramp B (right, southbound)
        ramp_end_x = 60.0 + cfg.directional_ramp_length_m * 0.7
        svg.add_circle(ramp_end_x, -cfg.freeway_width_m / 2.0 - 3, 3, style=Style(fill="#FF6600", stroke="none"))

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw dashed lane markings on ramps."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("lane_markings")

        # Dashed center line on loop ramp (white)
        loop_cx = 50.0
        loop_cy = -cfg.loop_radius_m + 5.0
        svg.add_arc(
            loop_cx, loop_cy, cfg.loop_radius_m,
            start_angle=100, end_angle=350,
            style=Style(stroke="#FFFFFF", stroke_width=1.2, fill="none", stroke_dasharray="8,6"),
        )

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("dimensions")

        half_w = cfg.freeway_width_m / 2.0

        # Freeway width
        svg.add_dimension(
            -200, -half_w,
            -200, half_w,
            f"{cfg.freeway_width_m}m",
            offset=12,
        )

        # Loop radius
        loop_cx = 50.0
        loop_cy = -cfg.loop_radius_m + 5.0
        svg.add_line(
            loop_cx, loop_cy,
            loop_cx + cfg.loop_radius_m, loop_cy,
            style=RoadStyles.DIMENSION,
        )
        svg.add_text(
            loop_cx + cfg.loop_radius_m / 2, loop_cy - 5,
            f"R={cfg.loop_radius_m}m",
            Style(stroke="#0066CC", font_size=9),
        )

        # Directional ramp length
        svg.add_dimension(
            -80, half_w + 120,
            -80 + cfg.directional_ramp_length_m * 0.9, half_w + 120,
            f"{cfg.directional_ramp_length_m}m ramp",
            offset=10,
        )

        # Ramp width callout
        svg.add_text(
            loop_cx + cfg.loop_radius_m + 15,
            loop_cy,
            f"Ramp w={cfg.ramp_width_m}m",
            Style(stroke="#0066CC", font_size=8),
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
            cfg.canvas_height / (2 * cfg.scale) - 20,
            "TRUMPET INTERCHANGE",
            Style(stroke="#333333", font_size=14),
        )

        # Road labels
        svg.add_text(-180, 20, "FREEWAY", Style(stroke="#FFFFFF", font_size=10))
        svg.add_text(130, 120, "BRANCH ROAD", Style(stroke="#666666", font_size=10))
        svg.add_text(55, -80, "LOOP RAMP", Style(stroke="#666666", font_size=9))
        svg.add_text(-20, 80, "RAMP A", Style(stroke="#666666", font_size=9))
        svg.add_text(150, -60, "RAMP B", Style(stroke="#666666", font_size=9))

        # Compass
        svg.add_compass(
            cfg.canvas_width / (2 * cfg.scale) - 40,
            cfg.canvas_height / (2 * cfg.scale) - 60,
            size=20,
        )

        # Scale bar
        svg.add_scale_bar(-200, -cfg.canvas_height / (2 * cfg.scale) + 30, length_m=50)

        svg.end_group()
