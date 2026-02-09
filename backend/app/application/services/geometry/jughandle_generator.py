"""
AXIOM Urban V2.0 - Jughandle Intersection Generator

Generates SVG visualizations for New Jersey Jughandle intersection designs.
A jughandle replaces direct left turns at a signalised intersection with
right-side ramp loops that route left-turning traffic around the block
before merging onto the cross road.  This reduces conflict points and
signal phases on the main road.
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
class JughandleConfig:
    """Configuration for Jughandle intersection generation."""

    # Geometry
    main_road_width_m: float = 20.0
    jughandle_radius_m: float = 30.0
    ramp_width_m: float = 6.0
    approach_length_m: float = 120.0
    lane_width_m: float = 3.5

    # Features
    include_signals: bool = True
    include_dimensions: bool = True

    # Driving side: "left" (LHT) or "right" (RHT)
    traffic_side: str = "left"

    # Visual settings
    scale: float = 2.0
    canvas_width: int = 1000
    canvas_height: int = 800


@dataclass
class JughandleResult:
    """Result from Jughandle intersection generation."""

    success: bool
    svg: str
    config: JughandleConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class JughandleGenerator:
    """
    Generator for New Jersey Jughandle intersection layouts.

    A jughandle eliminates direct left turns from the main road by
    providing ramp loops that exit to the right *before* the intersection,
    sweep around in a loop, and merge onto the cross road.

    Key features:
    - Eliminates left-turn phases on the main road
    - Right-turn-only exits keep through traffic flowing
    - Reduces conflict points vs. a conventional signalised intersection
    - Signal at the cross road handles the jughandle traffic

    Usage:
        gen = JughandleGenerator()
        result = gen.generate()
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: JughandleConfig | None = None

    def generate(
        self,
        main_road_width_m: float = 20.0,
        jughandle_radius_m: float = 30.0,
        ramp_width_m: float = 6.0,
        approach_length_m: float = 120.0,
        include_signals: bool = True,
        include_dimensions: bool = True,
        traffic_side: str = "left",
        record_primitives: bool = False,
        **kwargs,
    ) -> JughandleResult:
        """Generate a Jughandle intersection layout SVG."""
        try:
            self.config = JughandleConfig(
                main_road_width_m=main_road_width_m,
                jughandle_radius_m=jughandle_radius_m,
                ramp_width_m=ramp_width_m,
                approach_length_m=approach_length_m,
                include_signals=include_signals,
                include_dimensions=include_dimensions,
                traffic_side=(traffic_side if traffic_side in {"left", "right"} else "left"),
                **{k: v for k, v in kwargs.items() if hasattr(JughandleConfig, k)},
            )

            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#E8E8E8",
                scale=self.config.scale,
                record_primitives=record_primitives,
            )

            self._draw_main_road()
            self._draw_cross_road()
            self._draw_jughandle_ramps()
            self._draw_lane_markings()

            if self.config.include_signals:
                self._draw_signals()

            if self.config.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            return JughandleResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "Jughandle",
                    "conflict_points": 16,
                    "signal_phases": 2,
                    "jughandle_radius_m": jughandle_radius_m,
                    "traffic_side": self.config.traffic_side,
                    "primitives": primitives,
                },
            )

        except Exception as exc:
            return JughandleResult(
                success=False,
                svg="",
                config=self.config or JughandleConfig(),
                error=str(exc),
            )

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_main_road(self) -> None:
        """Draw the main road running East-West."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.main_road_width_m / 2.0
        total_len = cfg.approach_length_m + 40

        svg.begin_group("main_road")

        # Pavement
        svg.add_rect(
            -total_len, -half_w,
            total_len * 2, cfg.main_road_width_m,
            style=RoadStyles.PAVEMENT,
        )

        # Edge lines
        svg.add_line(-total_len, half_w, total_len, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-total_len, -half_w, total_len, -half_w, style=RoadStyles.EDGE_LINE)

        # Center line (double yellow)
        svg.add_line(-total_len, 0.5, total_len, 0.5, style=RoadStyles.CENTER_LINE)
        svg.add_line(-total_len, -0.5, total_len, -0.5, style=RoadStyles.CENTER_LINE)

        # Lane dashes
        lanes = int(cfg.main_road_width_m / cfg.lane_width_m)
        for i in range(1, lanes):
            y = -half_w + i * cfg.lane_width_m
            if abs(y) < 1.0:
                continue  # skip near center
            svg.add_line(-total_len, y, total_len, y, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_cross_road(self) -> None:
        """Draw the cross road running North-South."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.main_road_width_m / 2.0
        cross_half_w = cfg.main_road_width_m * 0.45
        cross_len = cfg.approach_length_m * 0.8

        svg.begin_group("cross_road")

        # North arm
        svg.add_rect(
            -cross_half_w, half_w,
            cross_half_w * 2, cross_len,
            style=RoadStyles.PAVEMENT,
        )
        svg.add_line(-cross_half_w, half_w, -cross_half_w, half_w + cross_len, style=RoadStyles.EDGE_LINE)
        svg.add_line(cross_half_w, half_w, cross_half_w, half_w + cross_len, style=RoadStyles.EDGE_LINE)
        svg.add_line(0, half_w + 5, 0, half_w + cross_len, style=RoadStyles.CENTER_LINE)

        # South arm
        svg.add_rect(
            -cross_half_w, -half_w - cross_len,
            cross_half_w * 2, cross_len,
            style=RoadStyles.PAVEMENT,
        )
        svg.add_line(-cross_half_w, -half_w, -cross_half_w, -half_w - cross_len, style=RoadStyles.EDGE_LINE)
        svg.add_line(cross_half_w, -half_w, cross_half_w, -half_w - cross_len, style=RoadStyles.EDGE_LINE)
        svg.add_line(0, -half_w - 5, 0, -half_w - cross_len, style=RoadStyles.CENTER_LINE)

        # Lane markings on cross road arms
        for arm_sign in (1, -1):
            for j in range(1, 3):
                x = -cross_half_w + j * cfg.lane_width_m
                if abs(x) < 1.0:
                    continue
                y_start = arm_sign * (half_w + 5)
                y_end = arm_sign * (half_w + cross_len)
                svg.add_line(x, y_start, x, y_end, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_jughandle_ramps(self) -> None:
        """Draw the jughandle loop ramps on both sides of the intersection."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("jughandle_ramps")

        # Determine ramp placement side based on traffic_side.
        # In LHT (left-hand traffic) the jughandle exits to the left,
        # in RHT it exits to the right.  We draw ramps in both near
        # quadrants for a full jughandle intersection.
        flip = -1.0 if cfg.traffic_side == "left" else 1.0

        ramp_style = Style(
            stroke="#555555",
            stroke_width=cfg.ramp_width_m * cfg.scale,
            fill="none",
            stroke_linecap="round",
        )
        ramp_edge = Style(
            stroke="#FFFFFF",
            stroke_width=1.0,
            fill="none",
            stroke_dasharray="6,4",
        )

        half_w = cfg.main_road_width_m / 2.0
        radius = cfg.jughandle_radius_m

        # --- Near-side jughandle (before intersection, eastbound) ---
        # Ramp center placed in the quadrant
        jh_cx = -radius - 15
        jh_cy = flip * (half_w + radius + 5)

        # 270° arc forming the loop
        svg.add_arc(jh_cx, jh_cy, radius, start_angle=0, end_angle=270, style=ramp_style)
        svg.add_arc(jh_cx, jh_cy, radius - cfg.ramp_width_m / 2.0, start_angle=5, end_angle=265, style=ramp_edge)
        svg.add_arc(jh_cx, jh_cy, radius + cfg.ramp_width_m / 2.0, start_angle=5, end_angle=265, style=RoadStyles.EDGE_LINE)

        # Connector stub – from ramp exit to the cross road
        exit_x = jh_cx
        exit_y = jh_cy - radius  # top of the arc
        svg.add_line(exit_x, exit_y, 0, exit_y, style=ramp_style)

        # --- Far-side jughandle (before intersection, westbound) ---
        jh2_cx = radius + 15
        jh2_cy = -flip * (half_w + radius + 5)

        svg.add_arc(jh2_cx, jh2_cy, radius, start_angle=180, end_angle=90, style=ramp_style)
        svg.add_arc(jh2_cx, jh2_cy, radius - cfg.ramp_width_m / 2.0, start_angle=175, end_angle=95, style=ramp_edge)
        svg.add_arc(jh2_cx, jh2_cy, radius + cfg.ramp_width_m / 2.0, start_angle=175, end_angle=95, style=RoadStyles.EDGE_LINE)

        # Connector stub to cross road
        exit2_x = jh2_cx
        exit2_y = jh2_cy + radius
        svg.add_line(exit2_x, exit2_y, 0, exit2_y, style=ramp_style)

        # Arrow hints showing direction of travel on ramps
        arrow_style = Style(stroke="#FFFFFF", stroke_width=1.5)
        # Near-side
        a1 = math.radians(45)
        ax, ay = jh_cx + radius * math.cos(a1), jh_cy + radius * math.sin(a1)
        tang = a1 - math.pi / 2  # tangent (CW)
        svg.add_arrow(ax, ay, ax + 4 * math.cos(tang), ay + 4 * math.sin(tang), head_size=4, style=arrow_style)

        # Far-side
        a2 = math.radians(135)
        bx, by = jh2_cx + radius * math.cos(a2), jh2_cy + radius * math.sin(a2)
        tang2 = a2 + math.pi / 2
        svg.add_arrow(bx, by, bx + 4 * math.cos(tang2), by + 4 * math.sin(tang2), head_size=4, style=arrow_style)

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw stop lines at the intersection."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.main_road_width_m / 2.0
        cross_half_w = cfg.main_road_width_m * 0.45

        svg.begin_group("stop_lines")

        # Stop lines on cross-road approaches
        svg.add_line(-cross_half_w, half_w + 2, cross_half_w, half_w + 2, style=RoadStyles.STOP_LINE)
        svg.add_line(-cross_half_w, -half_w - 2, cross_half_w, -half_w - 2, style=RoadStyles.STOP_LINE)

        # Stop lines on main-road approaches
        svg.add_line(-cfg.approach_length_m + 5, -half_w, -cfg.approach_length_m + 5, half_w, style=RoadStyles.STOP_LINE)
        svg.add_line(cfg.approach_length_m - 5, -half_w, cfg.approach_length_m - 5, half_w, style=RoadStyles.STOP_LINE)

        svg.end_group()

    def _draw_signals(self) -> None:
        """Draw traffic signal heads at the intersection."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.main_road_width_m / 2.0
        cross_half_w = cfg.main_road_width_m * 0.45

        svg.begin_group("signals")

        positions = [
            (-cross_half_w - 4, half_w + 4),
            (cross_half_w + 4, half_w + 4),
            (-cross_half_w - 4, -half_w - 4),
            (cross_half_w + 4, -half_w - 4),
        ]

        for x, y in positions:
            svg.add_circle(x, y, 2.5, style=Style(fill="#333333", stroke="none"))
            for idx, colour_style in enumerate([
                RoadStyles.SIGNAL_RED,
                RoadStyles.SIGNAL_YELLOW,
                RoadStyles.SIGNAL_GREEN,
            ]):
                oy = y + (idx - 1) * 2.2 * (1 if y > 0 else -1)
                svg.add_circle(x, oy, 0.9, style=colour_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.main_road_width_m / 2.0

        svg.begin_group("dimensions")

        # Main road width
        svg.add_dimension(
            -cfg.approach_length_m, -half_w,
            -cfg.approach_length_m, half_w,
            f"{cfg.main_road_width_m}m",
            offset=10,
        )

        # Jughandle radius
        flip = -1.0 if cfg.traffic_side == "left" else 1.0
        jh_cx = -cfg.jughandle_radius_m - 15
        jh_cy = flip * (half_w + cfg.jughandle_radius_m + 5)
        svg.add_line(jh_cx, jh_cy, jh_cx + cfg.jughandle_radius_m, jh_cy, style=RoadStyles.DIMENSION)
        svg.add_text(
            jh_cx + cfg.jughandle_radius_m / 2,
            jh_cy + 4,
            f"R={cfg.jughandle_radius_m}m",
            Style(stroke="#0066CC", font_size=8),
        )

        # Ramp width
        svg.add_text(
            jh_cx + cfg.jughandle_radius_m + 10,
            jh_cy,
            f"ramp w={cfg.ramp_width_m}m",
            Style(stroke="#0066CC", font_size=8),
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, labels, compass and scale bar."""
        cfg = self.config
        svg = self.svg
        half_w = cfg.main_road_width_m / 2.0

        svg.begin_group("annotations")

        # Title
        svg.add_text(
            0,
            cfg.canvas_height / (2 * cfg.scale) - 15,
            "JUGHANDLE INTERSECTION",
            Style(stroke="#333333", font_size=14),
        )

        # Road labels
        svg.add_text(-cfg.approach_length_m + 20, 3, "MAIN ROAD (E-W)", Style(stroke="#FFFFFF", font_size=9))
        svg.add_text(3, half_w + 30, "CROSS ROAD", Style(stroke="#FFFFFF", font_size=9))

        # Jughandle labels
        flip = -1.0 if cfg.traffic_side == "left" else 1.0
        svg.add_text(-cfg.jughandle_radius_m - 15, flip * (half_w + 12), "JUGHANDLE", Style(stroke="#666666", font_size=8))
        svg.add_text(cfg.jughandle_radius_m + 15, -flip * (half_w + 12), "JUGHANDLE", Style(stroke="#666666", font_size=8))

        # Compass
        svg.add_compass(
            cfg.canvas_width / (2 * cfg.scale) - 30,
            cfg.canvas_height / (2 * cfg.scale) - 50,
            size=18,
        )

        # Scale bar
        svg.add_scale_bar(-cfg.approach_length_m, -cfg.canvas_height / (2 * cfg.scale) + 25, length_m=30)

        svg.end_group()
