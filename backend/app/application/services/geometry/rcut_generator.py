"""
AXIOM Urban V4.0 - Restricted Crossing U-Turn (RCUT / J-Turn) Generator

Also known as a Superstreet or J-Turn intersection.
Side-street left turns and through movements are redirected via
downstream U-turns on the main arterial, leaving only right-in /
right-out at the main intersection.

Key features:
- Side-street traffic may only turn right onto the arterial
- To go left or straight, drivers turn right then U-turn downstream
- Main arterial signal can be 1 or 2 phases only
- Excellent for high-speed, high-volume arterials
- 40-60 % crash reduction vs. conventional signalised intersections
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


@dataclass
class RCUTConfig:
    """Configuration for RCUT generation."""

    main_road_width_m: float = 22.0
    side_road_width_m: float = 10.0
    median_width_m: float = 6.0
    approach_length_m: float = 180.0
    uturn_offset_m: float = 140.0
    uturn_bulb_radius_m: float = 14.0
    lane_width_m: float = 3.5
    include_signals: bool = True
    include_dimensions: bool = True
    scale: float = 1.3
    canvas_width: int = 1200
    canvas_height: int = 800


@dataclass
class RCUTResult:
    success: bool
    svg: str
    config: RCUTConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class RCUTGenerator:
    """Generator for Restricted Crossing U-Turn (RCUT / J-Turn) layouts."""

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: RCUTConfig | None = None

    def generate(
        self,
        main_road_width_m: float = 22.0,
        median_width_m: float = 6.0,
        include_dimensions: bool = True,
        record_primitives: bool = True,
        **kwargs: Any,
    ) -> RCUTResult:
        try:
            self.config = RCUTConfig(
                main_road_width_m=main_road_width_m,
                median_width_m=median_width_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(RCUTConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#E8E8E8",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            self._draw_main_road()
            self._draw_median()
            self._draw_side_roads()
            self._draw_uturn_bulbs()
            self._draw_turn_channels()
            self._draw_uturn_paths()
            self._draw_lane_markings()

            if cfg.include_signals:
                self._draw_signals()
            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []

            return RCUTResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "RCUT",
                    "main_road_width_m": cfg.main_road_width_m,
                    "median_width_m": cfg.median_width_m,
                    "uturn_offset_m": cfg.uturn_offset_m,
                    "signal_phases": 1,
                    "conflict_points": 8,
                    "crash_reduction_pct": 50,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return RCUTResult(
                success=False,
                svg="",
                config=self.config or RCUTConfig(),
                error=str(exc),
            )

    # -- drawing helpers ---------------------------------------------------

    def _half_road(self) -> float:
        cfg = self.config
        return cfg.main_road_width_m / 2 + cfg.median_width_m / 2

    def _total_ext(self) -> float:
        cfg = self.config
        return cfg.approach_length_m + cfg.uturn_offset_m

    def _draw_main_road(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("main_road")

        half_w = self._half_road()
        half_l = self._total_ext()

        svg.add_rect(-half_l, -half_w, half_l * 2, half_w * 2, style=RoadStyles.PAVEMENT)

        svg.add_line(-half_l, half_w, half_l, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_l, -half_w, half_l, -half_w, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_median(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("median")

        half_m = cfg.median_width_m / 2
        half_l = self._total_ext()

        svg.add_rect(-half_l, -half_m, half_l * 2, cfg.median_width_m, style=RoadStyles.ISLAND)

        # U-turn median openings
        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m
            svg.add_rect(cx - 9, -half_m, 18, cfg.median_width_m,
                         style=Style(fill="#555", stroke="none"))

        svg.end_group()

    def _draw_side_roads(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("side_roads")

        half_sw = cfg.side_road_width_m / 2
        half_road = self._half_road()
        ext = cfg.approach_length_m * 0.4

        # Side roads approach only to the edge — no through movement
        for sy in [1, -1]:
            y_start = sy * half_road
            svg.add_rect(-half_sw, y_start, cfg.side_road_width_m, sy * ext, style=RoadStyles.PAVEMENT)
            svg.add_line(0, y_start, 0, y_start + sy * ext, style=RoadStyles.CENTER_LINE)
            svg.add_line(half_sw, y_start, half_sw, y_start + sy * ext, style=RoadStyles.EDGE_LINE)
            svg.add_line(-half_sw, y_start, -half_sw, y_start + sy * ext, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_turn_channels(self) -> None:
        """Right-turn channelisation at the main intersection."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("turn_channels")

        half_road = self._half_road()
        half_sw = cfg.side_road_width_m / 2

        channel = Style(fill="#6B6B6B", stroke="#444", stroke_width=1)

        for sy in [1, -1]:
            for sx in [1, -1]:
                pts = [
                    (sx * half_sw, sy * half_road),
                    (sx * (half_sw + 10), sy * (half_road + sy * 2)),
                    (sx * (half_sw + 10), sy * (half_road)),
                ]
                svg.add_polyline(pts, channel, closed=True)

        svg.end_group()

    def _draw_uturn_bulbs(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("uturn_bulbs")

        half_road = self._half_road()
        r = cfg.uturn_bulb_radius_m
        bulb = Style(fill="#777", stroke="#555", stroke_width=1.5)

        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m
            svg.add_arc(cx, half_road + r * 0.3, r, 180, 360, style=bulb)
            svg.add_arc(cx, -half_road - r * 0.3, r, 0, 180, style=bulb)

        svg.end_group()

    def _draw_uturn_paths(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("uturn_paths")

        half_road = self._half_road()
        r = cfg.uturn_bulb_radius_m
        path_style = Style(stroke="#CC6600", stroke_width=2, stroke_dasharray="6,4", fill="none")

        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m

            svg.add_arc(cx, half_road + r * 0.3, r * 0.7, 180, 360, style=path_style)
            svg.add_arrow(cx + sx * r * 0.7, half_road + r * 0.3,
                          cx + sx * r * 0.7 - sx * 5, half_road + r * 0.3 - 3,
                          head_size=5, style=Style(stroke="#CC6600", stroke_width=1.5))

            svg.add_arc(cx, -half_road - r * 0.3, r * 0.7, 0, 180, style=path_style)
            svg.add_arrow(cx - sx * r * 0.7, -half_road - r * 0.3,
                          cx - sx * r * 0.7 + sx * 5, -half_road - r * 0.3 + 3,
                          head_size=5, style=Style(stroke="#CC6600", stroke_width=1.5))

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_road = self._half_road()
        half_l = self._total_ext()

        for sign in [1, -1]:
            base_y = sign * cfg.median_width_m / 2
            for lane in range(1, 3):
                y = base_y + sign * lane * cfg.lane_width_m
                svg.add_line(-half_l, y, half_l, y, style=RoadStyles.LANE_LINE)

        # Right-in / right-out only signs
        half_sw = cfg.side_road_width_m / 2
        svg.add_text(half_sw + 12, half_road + 8, "RIGHT ONLY", Style(stroke="#CC0000", font_size=7))
        svg.add_text(half_sw + 12, -half_road - 12, "RIGHT ONLY", Style(stroke="#CC0000", font_size=7))
        svg.add_text(-half_sw - 14, half_road + 8, "RIGHT ONLY", Style(stroke="#CC0000", font_size=7))
        svg.add_text(-half_sw - 14, -half_road - 12, "RIGHT ONLY", Style(stroke="#CC0000", font_size=7))

        svg.end_group()

    def _draw_signals(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_road = self._half_road()

        # Only the U-turn locations need signals (not the main intersection)
        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m
            for sy in [1, -1]:
                x = cx + sx * 10
                y = sy * (half_road + 6)
                svg.add_circle(x, y, 2.5, style=Style(fill="#333", stroke="none"))
                for idx, clr in enumerate([RoadStyles.SIGNAL_RED, RoadStyles.SIGNAL_YELLOW, RoadStyles.SIGNAL_GREEN]):
                    svg.add_circle(x, y + (idx - 1) * 2, 0.8, style=clr)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_road = self._half_road()

        svg.add_dimension(0, half_road + 35, cfg.uturn_offset_m, half_road + 35,
                          f"U-turn offset: {cfg.uturn_offset_m}m", offset=10)
        half_l = self._total_ext()
        svg.add_dimension(-half_l, -half_road - 30, half_l, -half_road - 30,
                          f"Corridor: {2 * half_l:.0f}m", offset=10)

        svg.end_group()

    def _draw_annotations(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_road = self._half_road()
        half_l = self._total_ext()

        svg.add_text(0, half_road + 60,
                     "RESTRICTED CROSSING U-TURN (RCUT / J-TURN)",
                     Style(stroke="#333", font_size=14))
        svg.add_text(0, half_road + 47,
                     "Side streets right-in / right-out only — U-turn downstream for left / through.",
                     Style(stroke="#666", font_size=9))

        svg.add_compass(half_l - 25, half_road + 55, size=18)
        svg.add_scale_bar(-half_l + 10, -half_road - 50, length_m=50)

        svg.end_group()
