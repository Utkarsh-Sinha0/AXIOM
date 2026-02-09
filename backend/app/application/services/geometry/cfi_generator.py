"""
AXIOM Urban V4.0 - Continuous Flow Intersection (CFI) Generator

Also known as a Displaced Left-Turn (DLT) intersection.
Left-turning traffic is displaced to the far side of oncoming traffic
*before* the main intersection, eliminating the left-turn phase from
the main signal and significantly increasing intersection capacity.

Key features:
- Left-turn vehicles cross opposing traffic upstream of the intersection
- Main intersection operates with just 2 phases (N-S / E-W)
- 30-40 % capacity increase over conventional signalised intersections
- Fewer conflict points (can drop from 32 to 16 for a full CFI)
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
class CFIConfig:
    """Configuration for CFI generation."""

    main_road_width_m: float = 20.0
    cross_road_width_m: float = 18.0
    approach_length_m: float = 160.0
    displaced_crossover_offset_m: float = 80.0
    crossover_angle_deg: float = 25.0
    channel_width_m: float = 4.0
    lane_width_m: float = 3.5
    include_signals: bool = True
    include_dimensions: bool = True
    scale: float = 1.6
    canvas_width: int = 1100
    canvas_height: int = 900


@dataclass
class CFIResult:
    success: bool
    svg: str
    config: CFIConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class CFIGenerator:
    """Generator for Continuous Flow Intersection (CFI / DLT) layouts."""

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: CFIConfig | None = None

    def generate(
        self,
        main_road_width_m: float = 20.0,
        cross_road_width_m: float = 18.0,
        include_dimensions: bool = True,
        record_primitives: bool = True,
        **kwargs: Any,
    ) -> CFIResult:
        try:
            self.config = CFIConfig(
                main_road_width_m=main_road_width_m,
                cross_road_width_m=cross_road_width_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(CFIConfig, k)},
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
            self._draw_cross_road()
            self._draw_displaced_left_channels()
            self._draw_intersection_box()
            self._draw_lane_markings()
            self._draw_islands()

            if cfg.include_signals:
                self._draw_signals()
            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []

            return CFIResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "CFI",
                    "main_road_width_m": cfg.main_road_width_m,
                    "cross_road_width_m": cfg.cross_road_width_m,
                    "crossover_offset_m": cfg.displaced_crossover_offset_m,
                    "signal_phases": 2,
                    "conflict_points": 16,
                    "capacity_gain_pct": 35,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return CFIResult(
                success=False,
                svg="",
                config=self.config or CFIConfig(),
                error=str(exc),
            )

    # -- drawing helpers ---------------------------------------------------

    def _draw_main_road(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("main_road")

        half_w = cfg.main_road_width_m / 2
        half_l = cfg.approach_length_m

        svg.add_rect(-half_l, -half_w, half_l * 2, cfg.main_road_width_m, style=RoadStyles.PAVEMENT)
        svg.add_line(-half_l, 0, half_l, 0, style=RoadStyles.CENTER_LINE)
        svg.add_line(-half_l, half_w, half_l, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_l, -half_w, half_l, -half_w, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_cross_road(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("cross_road")

        half_w = cfg.cross_road_width_m / 2
        half_l = cfg.approach_length_m * 0.7

        svg.add_rect(-half_w, -half_l, cfg.cross_road_width_m, half_l * 2, style=RoadStyles.PAVEMENT)
        svg.add_line(0, -half_l, 0, half_l, style=RoadStyles.CENTER_LINE)
        svg.add_line(half_w, -half_l, half_w, half_l, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_w, -half_l, -half_w, half_l, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_displaced_left_channels(self) -> None:
        """Draw the left-turn displacement channels on all four quadrants."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("displaced_channels")

        offset = cfg.displaced_crossover_offset_m
        cw = cfg.channel_width_m
        angle = math.radians(cfg.crossover_angle_deg)
        shift = cw / math.cos(angle) + 4.0

        half_mw = cfg.main_road_width_m / 2
        half_cw = cfg.cross_road_width_m / 2

        channel_style = Style(fill="#886644", stroke="#664422", stroke_width=1.2, opacity=0.55)

        # EB left channel (north side, displaced to left of opposing WB)
        for sx, sy in [(1, 1), (1, -1), (-1, 1), (-1, -1)]:
            xo = sx * offset
            yo = sy * (half_mw + shift)
            pts = [
                (xo, sy * half_mw),
                (xo + sx * cw * 3, yo),
                (xo + sx * (cw * 3 + cw), yo),
                (xo + sx * cw, sy * half_mw),
            ]
            svg.add_polyline(pts, channel_style, closed=True)

        svg.end_group()

    def _draw_intersection_box(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("intersection_box")

        half_mw = cfg.main_road_width_m / 2
        half_cw = cfg.cross_road_width_m / 2

        svg.add_rect(-half_cw, -half_mw, cfg.cross_road_width_m, cfg.main_road_width_m,
                      style=Style(fill="#555", stroke="none"))

        svg.end_group()

    def _draw_islands(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("islands")

        offset = cfg.displaced_crossover_offset_m
        half_mw = cfg.main_road_width_m / 2

        island_style = RoadStyles.ISLAND

        for sx in [1, -1]:
            for sy in [1, -1]:
                cx = sx * (offset + cfg.channel_width_m * 1.5)
                cy = sy * (half_mw + 2)
                svg.add_polyline(
                    [
                        (cx - sx * 6, cy),
                        (cx, cy + sy * 4),
                        (cx + sx * 6, cy),
                    ],
                    island_style,
                    closed=True,
                )

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_mw = cfg.main_road_width_m / 2
        half_cw = cfg.cross_road_width_m / 2
        half_l = cfg.approach_length_m

        # Stop lines on main road
        for sx in [1, -1]:
            x_stop = sx * (half_cw + 2)
            svg.add_line(x_stop, -half_mw + 2, x_stop, 0, style=RoadStyles.STOP_LINE)

        # Stop lines on cross road
        for sy in [1, -1]:
            y_stop = sy * (half_mw + 2)
            svg.add_line(-half_cw + 2, y_stop, 0, y_stop, style=RoadStyles.STOP_LINE)

        svg.end_group()

    def _draw_signals(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_mw = cfg.main_road_width_m / 2 + 6
        half_cw = cfg.cross_road_width_m / 2 + 6

        # Main intersection signals
        for x, y in [(half_cw, half_mw), (half_cw, -half_mw),
                      (-half_cw, half_mw), (-half_cw, -half_mw)]:
            svg.add_circle(x, y, 3, style=Style(fill="#333", stroke="none"))
            for idx, clr in enumerate([RoadStyles.SIGNAL_RED, RoadStyles.SIGNAL_YELLOW, RoadStyles.SIGNAL_GREEN]):
                svg.add_circle(x, y + (idx - 1) * 2.5, 1, style=clr)

        # Upstream crossover signals
        offset = cfg.displaced_crossover_offset_m
        for sx in [1, -1]:
            for sy in [1, -1]:
                sx_pos = sx * offset
                sy_pos = sy * (half_mw + 2)
                svg.add_circle(sx_pos, sy_pos, 2.5, style=Style(fill="#333", stroke="none"))

        svg.end_group()

    def _draw_dimensions(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_mw = cfg.main_road_width_m / 2
        offset = cfg.displaced_crossover_offset_m

        svg.add_dimension(-offset, half_mw + 30, offset, half_mw + 30,
                          f"Crossover offset: {offset}m", offset=10)
        svg.add_dimension(-cfg.approach_length_m, -half_mw - 20,
                          cfg.approach_length_m, -half_mw - 20,
                          f"Approach: {cfg.approach_length_m}m", offset=10)

        svg.end_group()

    def _draw_annotations(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_mw = cfg.main_road_width_m / 2

        svg.add_text(0, half_mw + 55,
                     "CONTINUOUS FLOW INTERSECTION (CFI / DLT)",
                     Style(stroke="#333", font_size=14))
        svg.add_text(0, half_mw + 42,
                     "Left turns displaced upstream — main signal needs only 2 phases.",
                     Style(stroke="#666", font_size=9))

        svg.add_compass(cfg.approach_length_m - 20, half_mw + 50, size=18)
        svg.add_scale_bar(-cfg.approach_length_m + 10, -half_mw - 45, length_m=40)

        svg.end_group()
