"""
AXIOM Urban V4.0 - Median U-Turn (MUT) Intersection Generator

Also known as a Michigan Left or Boulevard Left.
Direct left turns at the main intersection are prohibited; vehicles
instead proceed through, make a U-turn at a downstream median opening,
and then turn right.

Key features:
- Eliminates left-turn phases at the main intersection
- Main signal can operate with 2 phases (major improvement in throughput)
- 20-50 % reduction in overall intersection delay
- Well-proven on multi-lane divided arterials (common in Michigan, India)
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
class MUTConfig:
    """Configuration for MUT generation."""

    main_road_width_m: float = 20.0
    cross_road_width_m: float = 14.0
    median_width_m: float = 6.0
    approach_length_m: float = 160.0
    uturn_offset_m: float = 120.0
    uturn_bulb_radius_m: float = 12.0
    lane_width_m: float = 3.5
    include_signals: bool = True
    include_dimensions: bool = True
    scale: float = 1.4
    canvas_width: int = 1200
    canvas_height: int = 800


@dataclass
class MUTResult:
    success: bool
    svg: str
    config: MUTConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class MUTGenerator:
    """Generator for Median U-Turn (MUT / Michigan Left) intersection layouts."""

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: MUTConfig | None = None

    def generate(
        self,
        main_road_width_m: float = 20.0,
        median_width_m: float = 6.0,
        include_dimensions: bool = True,
        record_primitives: bool = True,
        **kwargs: Any,
    ) -> MUTResult:
        try:
            self.config = MUTConfig(
                main_road_width_m=main_road_width_m,
                median_width_m=median_width_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(MUTConfig, k)},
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
            self._draw_cross_road()
            self._draw_uturn_bulbs()
            self._draw_uturn_paths()
            self._draw_lane_markings()

            if cfg.include_signals:
                self._draw_signals()
            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []

            return MUTResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "MUT",
                    "main_road_width_m": cfg.main_road_width_m,
                    "median_width_m": cfg.median_width_m,
                    "uturn_offset_m": cfg.uturn_offset_m,
                    "signal_phases": 2,
                    "conflict_points": 12,
                    "delay_reduction_pct": 35,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return MUTResult(
                success=False,
                svg="",
                config=self.config or MUTConfig(),
                error=str(exc),
            )

    # -- drawing helpers ---------------------------------------------------

    def _draw_main_road(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("main_road")

        half_w = cfg.main_road_width_m / 2 + cfg.median_width_m / 2
        half_l = cfg.approach_length_m + cfg.uturn_offset_m

        svg.add_rect(-half_l, -half_w, half_l * 2, half_w * 2, style=RoadStyles.PAVEMENT)

        # Edge lines
        svg.add_line(-half_l, half_w, half_l, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_l, -half_w, half_l, -half_w, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_median(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("median")

        half_m = cfg.median_width_m / 2
        half_l = cfg.approach_length_m + cfg.uturn_offset_m

        svg.add_rect(-half_l, -half_m, half_l * 2, cfg.median_width_m, style=RoadStyles.ISLAND)

        # Cut openings at the u-turn locations
        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m
            svg.add_rect(cx - 8, -half_m, 16, cfg.median_width_m,
                         style=Style(fill="#555", stroke="none"))

        svg.end_group()

    def _draw_cross_road(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("cross_road")

        half_cw = cfg.cross_road_width_m / 2
        ext = cfg.approach_length_m * 0.5
        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2

        svg.add_rect(-half_cw, half_road, cfg.cross_road_width_m, ext, style=RoadStyles.PAVEMENT)
        svg.add_rect(-half_cw, -half_road - ext, cfg.cross_road_width_m, ext, style=RoadStyles.PAVEMENT)

        # Centre & edge lines
        svg.add_line(0, half_road, 0, half_road + ext, style=RoadStyles.CENTER_LINE)
        svg.add_line(0, -half_road, 0, -half_road - ext, style=RoadStyles.CENTER_LINE)
        svg.add_line(half_cw, half_road, half_cw, half_road + ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_cw, half_road, -half_cw, half_road + ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_cw, -half_road, half_cw, -half_road - ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_cw, -half_road, -half_cw, -half_road - ext, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_uturn_bulbs(self) -> None:
        """Draw the channelised U-turn median openings."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("uturn_bulbs")

        r = cfg.uturn_bulb_radius_m
        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2

        bulb_style = Style(fill="#777", stroke="#555", stroke_width=1.5)

        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m
            # Northern bulb (vehicles traveling EB wanting to go WB)
            svg.add_arc(cx, half_road + r * 0.3, r, 180, 360, style=bulb_style)
            # Southern bulb
            svg.add_arc(cx, -half_road - r * 0.3, r, 0, 180, style=bulb_style)

        svg.end_group()

    def _draw_uturn_paths(self) -> None:
        """Draw dashed arrows indicating the U-turn movement."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("uturn_paths")

        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2
        r = cfg.uturn_bulb_radius_m

        path_style = Style(stroke="#CC6600", stroke_width=2, stroke_dasharray="6,4", fill="none")

        for sx in [1, -1]:
            cx = sx * cfg.uturn_offset_m

            # Northern U-turn path arc (180 deg)
            svg.add_arc(cx, half_road + r * 0.3, r * 0.7, 180, 360, style=path_style)
            svg.add_arrow(cx + sx * r * 0.7, half_road + r * 0.3,
                          cx + sx * r * 0.7 - sx * 5, half_road + r * 0.3 - 3,
                          head_size=5, style=Style(stroke="#CC6600", stroke_width=1.5))

            # Southern U-turn path arc
            svg.add_arc(cx, -half_road - r * 0.3, r * 0.7, 0, 180, style=path_style)
            svg.add_arrow(cx - sx * r * 0.7, -half_road - r * 0.3,
                          cx - sx * r * 0.7 + sx * 5, -half_road - r * 0.3 + 3,
                          head_size=5, style=Style(stroke="#CC6600", stroke_width=1.5))

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2
        half_l = cfg.approach_length_m + cfg.uturn_offset_m
        half_mw = cfg.main_road_width_m / 2

        # Lane lines (dashed) for each carriageway
        for sign in [1, -1]:
            base_y = sign * cfg.median_width_m / 2
            for lane in range(1, 3):
                y = base_y + sign * lane * cfg.lane_width_m
                svg.add_line(-half_l, y, half_l, y, style=RoadStyles.LANE_LINE)

        # Stop lines at main intersection
        half_cw = cfg.cross_road_width_m / 2
        for sx in [1, -1]:
            x_stop = sx * (half_cw + 2)
            svg.add_line(x_stop, cfg.median_width_m / 2, x_stop, half_road, style=RoadStyles.STOP_LINE)
            svg.add_line(x_stop, -cfg.median_width_m / 2, x_stop, -half_road, style=RoadStyles.STOP_LINE)

        # "NO LEFT TURN" text at main intersection
        svg.add_text(0, half_road + 4, "NO DIRECT LEFT", Style(stroke="#CC0000", font_size=7))
        svg.add_text(0, -half_road - 8, "NO DIRECT LEFT", Style(stroke="#CC0000", font_size=7))

        svg.end_group()

    def _draw_signals(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2
        half_cw = cfg.cross_road_width_m / 2 + 5

        for x, y in [(half_cw, half_road + 5), (half_cw, -half_road - 5),
                      (-half_cw, half_road + 5), (-half_cw, -half_road - 5)]:
            svg.add_circle(x, y, 3, style=Style(fill="#333", stroke="none"))
            for idx, clr in enumerate([RoadStyles.SIGNAL_RED, RoadStyles.SIGNAL_YELLOW, RoadStyles.SIGNAL_GREEN]):
                svg.add_circle(x, y + (idx - 1) * 2.5, 1, style=clr)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2

        svg.add_dimension(0, half_road + 30, cfg.uturn_offset_m, half_road + 30,
                          f"U-turn offset: {cfg.uturn_offset_m}m", offset=10)
        svg.add_dimension(
            -cfg.approach_length_m - cfg.uturn_offset_m, -half_road - 25,
            cfg.approach_length_m + cfg.uturn_offset_m, -half_road - 25,
            f"Corridor: {2 * (cfg.approach_length_m + cfg.uturn_offset_m):.0f}m", offset=10,
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_road = cfg.main_road_width_m / 2 + cfg.median_width_m / 2

        svg.add_text(0, half_road + 55,
                     "MEDIAN U-TURN INTERSECTION (MUT / MICHIGAN LEFT)",
                     Style(stroke="#333", font_size=14))
        svg.add_text(0, half_road + 42,
                     "Left turns routed via downstream U-turn — 2-phase main signal.",
                     Style(stroke="#666", font_size=9))

        total_ext = cfg.approach_length_m + cfg.uturn_offset_m
        svg.add_compass(total_ext - 20, half_road + 50, size=18)
        svg.add_scale_bar(-total_ext + 10, -half_road - 45, length_m=40)

        svg.end_group()
