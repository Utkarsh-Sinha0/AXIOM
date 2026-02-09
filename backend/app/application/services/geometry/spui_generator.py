"""
AXIOM Urban V4.0 - Single-Point Urban Interchange (SPUI) Generator

Generates parametric SVG visualizations for SPUI designs.
A SPUI routes all left-turn movements through a single signalised
intersection point located above (or below) the freeway, dramatically
reducing the number of signal phases needed.

Key features:
- All left turns conflict at one point -> single signal phase
- Fewer signal phases than a conventional diamond (2 vs 4+)
- High capacity for left-turn heavy corridors
- Grade-separated through movements on the freeway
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
class SPUIConfig:
    """Configuration for SPUI generation."""

    lane_count: int = 4
    lane_width_m: float = 3.5
    bridge_width_m: float = 30.0
    bridge_length_m: float = 80.0
    approach_length_m: float = 120.0
    ramp_width_m: float = 8.0
    ramp_flare_m: float = 15.0
    median_width_m: float = 5.0
    include_crosswalks: bool = True
    include_signals: bool = True
    include_dimensions: bool = True
    scale: float = 2.0
    canvas_width: int = 1000
    canvas_height: int = 800


@dataclass
class SPUIResult:
    """Result from SPUI generation."""

    success: bool
    svg: str
    config: SPUIConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class SPUIGenerator:
    """Generator for Single-Point Urban Interchange (SPUI) layouts."""

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: SPUIConfig | None = None

    def generate(
        self,
        bridge_width_m: float = 30.0,
        bridge_length_m: float = 80.0,
        include_dimensions: bool = True,
        record_primitives: bool = True,
        **kwargs: Any,
    ) -> SPUIResult:
        try:
            self.config = SPUIConfig(
                bridge_width_m=bridge_width_m,
                bridge_length_m=bridge_length_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(SPUIConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#E8E8E8",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            self._draw_freeway()
            self._draw_bridge_deck()
            self._draw_ramps()
            self._draw_arterial()
            self._draw_intersection_point()
            self._draw_lane_markings()

            if cfg.include_crosswalks:
                self._draw_crosswalks()
            if cfg.include_signals:
                self._draw_signals()
            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []

            return SPUIResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "SPUI",
                    "bridge_width_m": cfg.bridge_width_m,
                    "bridge_length_m": cfg.bridge_length_m,
                    "signal_phases": 2,
                    "conflict_points": 10,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return SPUIResult(
                success=False,
                svg="",
                config=self.config or SPUIConfig(),
                error=str(exc),
            )

    # -- drawing helpers ---------------------------------------------------

    def _draw_freeway(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("freeway")

        half_bw = cfg.bridge_width_m / 2
        half_bl = cfg.bridge_length_m / 2

        # Freeway runs horizontally under the bridge deck
        fw_half_w = cfg.lane_count * cfg.lane_width_m / 2 + cfg.median_width_m / 2
        fw_ext = half_bl + cfg.approach_length_m

        svg.add_rect(-fw_ext, -fw_half_w, fw_ext * 2, fw_half_w * 2, style=RoadStyles.ASPHALT)

        # Centre line
        svg.add_line(-fw_ext, 0, fw_ext, 0, style=RoadStyles.CENTER_LINE)

        # Edge lines
        svg.add_line(-fw_ext, fw_half_w, fw_ext, fw_half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-fw_ext, -fw_half_w, fw_ext, -fw_half_w, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_bridge_deck(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("bridge_deck")

        half_bw = cfg.bridge_width_m / 2
        half_bl = cfg.bridge_length_m / 2

        # Shadow
        svg.add_rect(-half_bw + 3, -half_bl - 3, cfg.bridge_width_m, cfg.bridge_length_m,
                      style=Style(fill="#999", stroke="none", opacity=0.3))

        # Deck surface (arterial over freeway)
        svg.add_rect(-half_bw, -half_bl, cfg.bridge_width_m, cfg.bridge_length_m,
                      style=Style(fill="#555", stroke="#333", stroke_width=2))

        # Deck lane lines
        lanes = 4
        for i in range(1, lanes):
            x_off = -half_bw + i * (cfg.bridge_width_m / lanes)
            svg.add_line(x_off, -half_bl + 5, x_off, half_bl - 5, style=RoadStyles.LANE_LINE)

        svg.add_text(0, 0, "ARTERIAL OVERPASS", Style(stroke="#FFF", font_size=10))
        svg.end_group()

    def _draw_ramps(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("ramps")

        half_bl = cfg.bridge_length_m / 2
        rw = cfg.ramp_width_m
        flare = cfg.ramp_flare_m
        ramp_style = Style(fill="#6B6B6B", stroke="#444", stroke_width=1)

        # Four diagonal ramps connecting arterial deck to freeway
        for sx, sy in [(1, 1), (1, -1), (-1, 1), (-1, -1)]:
            pts = [
                (sx * (cfg.bridge_width_m / 2), sy * half_bl),
                (sx * (cfg.bridge_width_m / 2 + flare), sy * (half_bl + rw * 1.8)),
                (sx * (cfg.bridge_width_m / 2 + flare + rw), sy * (half_bl + rw * 1.8)),
                (sx * (cfg.bridge_width_m / 2 + rw), sy * half_bl),
            ]
            svg.add_polyline(pts, ramp_style, closed=True)

        svg.end_group()

    def _draw_arterial(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("arterial")

        half_bw = cfg.bridge_width_m / 2
        half_bl = cfg.bridge_length_m / 2
        ext = half_bl + cfg.approach_length_m

        # Vertical approach roads (N-S)
        svg.add_rect(-half_bw, half_bl, cfg.bridge_width_m, ext - half_bl, style=RoadStyles.PAVEMENT)
        svg.add_rect(-half_bw, -ext, cfg.bridge_width_m, ext - half_bl, style=RoadStyles.PAVEMENT)

        svg.end_group()

    def _draw_intersection_point(self) -> None:
        """Highlight the single conflict point on the deck."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("single_point")

        svg.add_circle(0, 0, 6, style=Style(fill="#FF6600", stroke="#CC4400", stroke_width=2, opacity=0.7))
        svg.add_text(0, -10, "SINGLE CONFLICT POINT", Style(stroke="#CC4400", font_size=8))

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_bw = cfg.bridge_width_m / 2
        half_bl = cfg.bridge_length_m / 2
        ext = half_bl + cfg.approach_length_m

        # Approach center lines
        svg.add_line(0, half_bl, 0, ext, style=RoadStyles.CENTER_LINE)
        svg.add_line(0, -half_bl, 0, -ext, style=RoadStyles.CENTER_LINE)

        # Edge lines for approaches
        svg.add_line(-half_bw, half_bl, -half_bw, ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_bw, half_bl, half_bw, ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_bw, -half_bl, -half_bw, -ext, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_bw, -half_bl, half_bw, -ext, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_crosswalks(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("crosswalks")

        half_bw = cfg.bridge_width_m / 2
        half_bl = cfg.bridge_length_m / 2
        stripe_spacing = 1.5

        for y_sign in [1, -1]:
            y_base = y_sign * (half_bl + 8)
            for i in range(8):
                sx = -half_bw + 4 + i * (cfg.bridge_width_m - 8) / 7
                svg.add_line(sx, y_base - 1.5, sx, y_base + 1.5, style=RoadStyles.CROSSWALK)

        svg.end_group()

    def _draw_signals(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_bw = cfg.bridge_width_m / 2 + 6
        half_bl = cfg.bridge_length_m / 2 + 6

        positions = [
            (half_bw, half_bl),
            (half_bw, -half_bl),
            (-half_bw, half_bl),
            (-half_bw, -half_bl),
        ]
        for x, y in positions:
            svg.add_circle(x, y, 3, style=Style(fill="#333", stroke="none"))
            for idx, clr in enumerate([RoadStyles.SIGNAL_RED, RoadStyles.SIGNAL_YELLOW, RoadStyles.SIGNAL_GREEN]):
                svg.add_circle(x, y + (idx - 1) * 2.5, 1, style=clr)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_bw = cfg.bridge_width_m / 2
        half_bl = cfg.bridge_length_m / 2
        fw_half_w = cfg.lane_count * cfg.lane_width_m / 2 + cfg.median_width_m / 2

        svg.add_dimension(-half_bw, fw_half_w + 20, half_bw, fw_half_w + 20,
                          f"Bridge: {cfg.bridge_width_m}m", offset=10)
        svg.add_dimension(-half_bl - 30, -half_bw, -half_bl - 30, half_bw,
                          f"{cfg.bridge_length_m}m", offset=10)

        svg.end_group()

    def _draw_annotations(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        fw_half_w = cfg.lane_count * cfg.lane_width_m / 2 + cfg.median_width_m / 2

        svg.add_text(0, fw_half_w + 50, "SINGLE-POINT URBAN INTERCHANGE (SPUI)",
                     Style(stroke="#333", font_size=14))
        svg.add_text(0, fw_half_w + 38,
                     "All left turns converge at one signal point above the freeway.",
                     Style(stroke="#666", font_size=9))

        svg.add_compass(cfg.bridge_length_m / 2 + 40, fw_half_w + 40, size=18)
        svg.add_scale_bar(-cfg.bridge_length_m / 2 - 20, -fw_half_w - 50, length_m=30)

        svg.end_group()
