"""
AXIOM Urban V4.0 - Grade Separated Interchange (Diamond) Generator

Generates parametric SVG plan-view visualizations for a diamond-type
grade-separated interchange.

In a diamond interchange the freeway passes straight through on one level
while an arterial crosses on a bridge above (or below).  Four diagonal
ramps connect the two roads, and signalised intersections sit at each
ramp terminal on the arterial.

Key features:
- Freeway (horizontal) with continuous through lanes
- Arterial (vertical) crossing on a bridge
- Four diamond ramps with merge/diverge tapers
- Signal positions at ramp-terminal intersections
- Lane markings on both levels and ramps
- Dimension annotations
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
class GradeSeparatedConfig:
    """Configuration for grade-separated diamond interchange generation."""

    # Road widths
    freeway_width_m: float = 24.0
    arterial_width_m: float = 18.0

    # Bridge
    bridge_length_m: float = 60.0  # arterial bridge span over freeway

    # Ramps
    ramp_width_m: float = 8.0
    ramp_length_m: float = 100.0

    # Approaches
    approach_length_m: float = 120.0

    # Features
    include_signals: bool = True
    include_dimensions: bool = True

    # Visual settings
    scale: float = 1.5
    canvas_width: int = 1100
    canvas_height: int = 800


@dataclass
class GradeSeparatedResult:
    """Result from grade-separated interchange generation."""

    success: bool
    svg: str
    config: GradeSeparatedConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class GradeSeparatedGenerator:
    """
    Generator for diamond-type grade-separated interchange layouts.

    The plan view shows a horizontal freeway and a vertical arterial
    crossing on a bridge.  Four ramps form the classic diamond pattern.

    Usage:
        gen = GradeSeparatedGenerator()
        result = gen.generate(freeway_width_m=24, ramp_length_m=100)
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: GradeSeparatedConfig | None = None

    def generate(
        self,
        freeway_width_m: float = 24.0,
        arterial_width_m: float = 18.0,
        include_dimensions: bool = True,
        record_primitives: bool = False,
        **kwargs: Any,
    ) -> GradeSeparatedResult:
        """
        Generate a grade-separated diamond interchange SVG.

        Args:
            freeway_width_m: Total freeway width.
            arterial_width_m: Total arterial width.
            include_dimensions: Include dimension annotations.
            record_primitives: Record drawing primitives in metadata.
            **kwargs: Additional GradeSeparatedConfig fields.

        Returns:
            GradeSeparatedResult with SVG string and metadata.
        """
        try:
            self.config = GradeSeparatedConfig(
                freeway_width_m=freeway_width_m,
                arterial_width_m=arterial_width_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(GradeSeparatedConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#E8E8E8",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            # Draw back-to-front
            self._draw_freeway()
            self._draw_ramps()
            self._draw_bridge_shadow()
            self._draw_bridge_deck()
            self._draw_arterial_approaches()
            self._draw_freeway_lane_markings()
            self._draw_bridge_lane_markings()
            self._draw_arterial_lane_markings()
            self._draw_ramp_lane_markings()
            self._draw_merge_diverge_arrows()

            if cfg.include_signals:
                self._draw_signals()

            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            return GradeSeparatedResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "Grade Separated Interchange",
                    "interchange_form": "Diamond",
                    "signal_phases": "2 per ramp terminal",
                    "conflict_points": 16,
                    "ramp_terminals": 4,
                    "dimensions": {
                        "freeway_width_m": cfg.freeway_width_m,
                        "arterial_width_m": cfg.arterial_width_m,
                        "bridge_length_m": cfg.bridge_length_m,
                        "ramp_width_m": cfg.ramp_width_m,
                        "ramp_length_m": cfg.ramp_length_m,
                    },
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return GradeSeparatedResult(
                success=False,
                svg="",
                config=self.config or GradeSeparatedConfig(),
                error=str(exc),
            )

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_freeway(self) -> None:
        """Draw the horizontal freeway at grade."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("freeway")

        half_fw = cfg.freeway_width_m / 2
        ext = cfg.bridge_length_m / 2 + cfg.ramp_length_m + cfg.approach_length_m
        total_len = ext * 2

        svg.add_rect(-ext, -half_fw, total_len, cfg.freeway_width_m,
                      style=RoadStyles.ASPHALT)

        svg.end_group()

    def _draw_ramps(self) -> None:
        """Draw four diamond ramps connecting freeway to arterial."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("ramps")

        half_fw = cfg.freeway_width_m / 2
        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2
        ramp_style = Style(fill="#6B6B6B", stroke="#444444", stroke_width=1)
        rw = cfg.ramp_width_m
        rl = cfg.ramp_length_m

        # Ramp geometry: each ramp is a quadrilateral connecting a point on
        # the freeway edge to a point on the arterial approach, offset by
        # the ramp width.
        #
        # Quadrant signs: (x_sign, y_sign) for the four quadrants.
        #   NE (+,+)  NW (-,+)  SE (+,-)  SW (-,-)
        for x_sign, y_sign in [(1, 1), (-1, 1), (1, -1), (-1, -1)]:
            # Freeway attachment: along freeway edge at y = ±half_fw
            # displaced from bridge centre by a small offset
            fw_attach_x = x_sign * (half_art + rw * 0.5)
            fw_attach_y = y_sign * half_fw

            # Arterial attachment: along arterial edge at x = ±half_art
            # displaced vertically toward the bridge
            art_attach_x = x_sign * half_art
            art_attach_y = y_sign * (half_fw + rl * 0.65)

            # Build a quadrilateral for the ramp surface
            pts = [
                (fw_attach_x - x_sign * rw / 2, fw_attach_y),
                (fw_attach_x + x_sign * rw / 2, fw_attach_y),
                (art_attach_x + x_sign * rw / 2, art_attach_y),
                (art_attach_x - x_sign * rw / 2, art_attach_y),
            ]
            svg.add_polyline(pts, ramp_style, closed=True)

        svg.end_group()

    def _draw_bridge_shadow(self) -> None:
        """Draw shadow for the arterial bridge to indicate grade separation."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("bridge_shadow")

        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2
        shadow_dx = 4
        shadow_dy = -4

        svg.add_rect(
            -half_art + shadow_dx,
            -half_bridge + shadow_dy,
            cfg.arterial_width_m,
            cfg.bridge_length_m,
            style=Style(fill="#888888", stroke="none", opacity=0.35),
        )

        svg.end_group()

    def _draw_bridge_deck(self) -> None:
        """Draw the arterial bridge deck crossing over the freeway."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("bridge_deck")

        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2

        # Deck surface
        svg.add_rect(
            -half_art,
            -half_bridge,
            cfg.arterial_width_m,
            cfg.bridge_length_m,
            style=Style(fill="#555555", stroke="#333333", stroke_width=2),
        )

        # Barrier walls
        barrier = Style(stroke="#AAAAAA", stroke_width=2.5, fill="none")
        svg.add_line(-half_art, -half_bridge, -half_art, half_bridge, style=barrier)
        svg.add_line(half_art, -half_bridge, half_art, half_bridge, style=barrier)

        # Label
        svg.add_text(0, 0, "ARTERIAL BRIDGE", Style(stroke="#FFFFFF", font_size=9),
                     rotation=-90)

        svg.end_group()

    def _draw_arterial_approaches(self) -> None:
        """Draw the arterial approach roads north and south of the bridge."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("arterial_approaches")

        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2
        approach_ext = half_bridge + cfg.ramp_length_m + cfg.approach_length_m

        # North approach
        svg.add_rect(
            -half_art,
            half_bridge,
            cfg.arterial_width_m,
            approach_ext - half_bridge,
            style=RoadStyles.PAVEMENT,
        )

        # South approach
        svg.add_rect(
            -half_art,
            -approach_ext,
            cfg.arterial_width_m,
            approach_ext - half_bridge,
            style=RoadStyles.PAVEMENT,
        )

        svg.end_group()

    def _draw_freeway_lane_markings(self) -> None:
        """Draw lane markings on the freeway."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("freeway_markings")

        half_fw = cfg.freeway_width_m / 2
        ext = cfg.bridge_length_m / 2 + cfg.ramp_length_m + cfg.approach_length_m
        lane_w = 3.5  # standard lane width

        # Edge lines
        svg.add_line(-ext, half_fw, ext, half_fw, style=RoadStyles.EDGE_LINE)
        svg.add_line(-ext, -half_fw, ext, -half_fw, style=RoadStyles.EDGE_LINE)

        # Center line (double yellow)
        for off in [-0.5, 0.5]:
            svg.add_line(-ext, off, ext, off, style=RoadStyles.CENTER_LINE)

        # Lane lines
        num_lanes_half = max(1, int(half_fw / lane_w))
        for direction in [1, -1]:
            for lane_i in range(1, num_lanes_half):
                y = direction * lane_i * lane_w
                if abs(y) < half_fw - 0.5:
                    svg.add_line(-ext, y, ext, y, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_bridge_lane_markings(self) -> None:
        """Draw lane markings on the bridge deck."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("bridge_markings")

        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2
        inset = 3
        lane_w = 3.5

        # Center line (vertical)
        svg.add_line(0, -half_bridge + inset, 0, half_bridge - inset,
                     style=RoadStyles.CENTER_LINE)

        # Lane lines
        num_lanes_half = max(1, int(half_art / lane_w))
        for direction in [1, -1]:
            for lane_i in range(1, num_lanes_half):
                x = direction * lane_i * lane_w
                if abs(x) < half_art - 0.5:
                    svg.add_line(x, -half_bridge + inset, x, half_bridge - inset,
                                 style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_arterial_lane_markings(self) -> None:
        """Draw lane markings on arterial approaches."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("arterial_markings")

        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2
        approach_ext = half_bridge + cfg.ramp_length_m + cfg.approach_length_m
        lane_w = 3.5

        # Edge lines (north and south)
        for y_sign in [1, -1]:
            y_start = y_sign * half_bridge
            y_end = y_sign * approach_ext
            svg.add_line(-half_art, y_start, -half_art, y_end,
                         style=RoadStyles.EDGE_LINE)
            svg.add_line(half_art, y_start, half_art, y_end,
                         style=RoadStyles.EDGE_LINE)

        # Center line on approaches
        for y_sign in [1, -1]:
            y_start = y_sign * half_bridge
            y_end = y_sign * approach_ext
            svg.add_line(0, y_start, 0, y_end, style=RoadStyles.CENTER_LINE)

        # Lane lines on approaches
        num_lanes_half = max(1, int(half_art / lane_w))
        for y_sign in [1, -1]:
            y_start = y_sign * half_bridge
            y_end = y_sign * approach_ext
            for direction in [1, -1]:
                for lane_i in range(1, num_lanes_half):
                    x = direction * lane_i * lane_w
                    if abs(x) < half_art - 0.5:
                        svg.add_line(x, y_start, x, y_end,
                                     style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_ramp_lane_markings(self) -> None:
        """Draw edge and center markings on ramps."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("ramp_markings")

        half_fw = cfg.freeway_width_m / 2
        half_art = cfg.arterial_width_m / 2
        rw = cfg.ramp_width_m
        rl = cfg.ramp_length_m
        ramp_edge = Style(stroke="#CCCCCC", stroke_width=1, fill="none")

        for x_sign, y_sign in [(1, 1), (-1, 1), (1, -1), (-1, -1)]:
            fx = x_sign * (half_art + rw * 0.5)
            fy = y_sign * half_fw
            ax = x_sign * half_art
            ay = y_sign * (half_fw + rl * 0.65)

            # Center line of ramp
            svg.add_line(fx, fy, ax, ay, style=Style(
                stroke="#FFFFFF", stroke_width=1, fill="none",
                stroke_dasharray="6,4",
            ))

        svg.end_group()

    def _draw_merge_diverge_arrows(self) -> None:
        """Draw arrows showing traffic flow on ramps."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("flow_arrows")

        half_fw = cfg.freeway_width_m / 2
        half_art = cfg.arterial_width_m / 2
        rw = cfg.ramp_width_m
        rl = cfg.ramp_length_m
        arrow_style = Style(stroke="#FFFFFF", stroke_width=1.2, fill="none")

        for x_sign, y_sign in [(1, 1), (-1, 1), (1, -1), (-1, -1)]:
            fx = x_sign * (half_art + rw * 0.5)
            fy = y_sign * half_fw
            ax = x_sign * half_art
            ay = y_sign * (half_fw + rl * 0.65)

            # Midpoint of ramp
            mx = (fx + ax) / 2
            my = (fy + ay) / 2

            # Arrow direction: on-ramps go from arterial toward freeway,
            # off-ramps go from freeway toward arterial.
            # Convention: NE & SW are on-ramps, NW & SE are off-ramps
            if x_sign * y_sign > 0:
                # On-ramp: arterial -> freeway (toward fx, fy)
                svg.add_arrow(ax, ay, mx, my, head_size=5, style=arrow_style)
            else:
                # Off-ramp: freeway -> arterial (toward ax, ay)
                svg.add_arrow(fx, fy, mx, my, head_size=5, style=arrow_style)

        # Through-arrows on freeway
        ext = cfg.bridge_length_m / 2 + cfg.ramp_length_m + cfg.approach_length_m
        lane_y_top = cfg.freeway_width_m / 4
        lane_y_bot = -cfg.freeway_width_m / 4
        for i in range(5):
            ax = -ext + 30 + i * (ext * 2 - 60) / 4
            svg.add_arrow(ax, lane_y_top, ax + 14, lane_y_top,
                          head_size=5, style=arrow_style)
            svg.add_arrow(ax, lane_y_bot, ax + 14, lane_y_bot,
                          head_size=5, style=arrow_style)

        # Through-arrows on arterial approaches (vertical)
        approach_ext = cfg.bridge_length_m / 2 + cfg.ramp_length_m + cfg.approach_length_m
        half_bridge = cfg.bridge_length_m / 2
        for y_sign in [1, -1]:
            y_base = y_sign * (half_bridge + 20)
            for i in range(2):
                ay = y_base + y_sign * i * 30
                for x_off in [cfg.arterial_width_m / 4, -cfg.arterial_width_m / 4]:
                    svg.add_arrow(x_off, ay, x_off, ay + y_sign * 12,
                                  head_size=5, style=arrow_style)

        svg.end_group()

    def _draw_signals(self) -> None:
        """Draw traffic signal positions at the four ramp terminals."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_fw = cfg.freeway_width_m / 2
        half_art = cfg.arterial_width_m / 2
        rl = cfg.ramp_length_m

        # Ramp terminals are located where ramps meet the arterial,
        # approximately at (±half_art, ±(half_fw + rl*0.65))
        terminal_positions = []
        for x_sign in [1, -1]:
            for y_sign in [1, -1]:
                tx = x_sign * (half_art + 5)
                ty = y_sign * (half_fw + rl * 0.65)
                terminal_positions.append((tx, ty))

        signal_size = 3

        for x, y in terminal_positions:
            # Signal pole
            svg.add_circle(x, y, signal_size,
                           style=Style(fill="#333333", stroke="none"))

            # Signal head (3 lights)
            for idx, clr_style in enumerate([
                RoadStyles.SIGNAL_RED,
                RoadStyles.SIGNAL_YELLOW,
                RoadStyles.SIGNAL_GREEN,
            ]):
                offset_x = x + (idx - 1) * 2.5 * (1 if x > 0 else -1)
                svg.add_circle(offset_x, y, 1, style=clr_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_fw = cfg.freeway_width_m / 2
        half_art = cfg.arterial_width_m / 2
        half_bridge = cfg.bridge_length_m / 2
        ext = half_bridge + cfg.ramp_length_m + cfg.approach_length_m

        # Freeway width (vertical dimension on left)
        svg.add_dimension(
            -ext - 10, -half_fw,
            -ext - 10, half_fw,
            f"Freeway: {cfg.freeway_width_m:.0f}m",
            offset=10,
        )

        # Arterial width (horizontal dimension at top)
        approach_top = half_bridge + cfg.ramp_length_m + cfg.approach_length_m
        svg.add_dimension(
            -half_art, approach_top + 10,
            half_art, approach_top + 10,
            f"Arterial: {cfg.arterial_width_m:.0f}m",
            offset=8,
        )

        # Bridge length (vertical dimension on right)
        svg.add_dimension(
            half_art + 20, -half_bridge,
            half_art + 20, half_bridge,
            f"Bridge: {cfg.bridge_length_m:.0f}m",
            offset=8,
        )

        # Ramp length (diagonal — approximate with horizontal)
        ramp_top_y = half_fw + cfg.ramp_length_m * 0.65
        svg.add_dimension(
            half_art + 20, half_fw,
            half_art + 20, ramp_top_y,
            f"Ramp: {cfg.ramp_length_m:.0f}m",
            offset=8,
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, compass, scale bar, and legend."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_fw = cfg.freeway_width_m / 2
        ext = cfg.bridge_length_m / 2 + cfg.ramp_length_m + cfg.approach_length_m
        approach_top = cfg.bridge_length_m / 2 + cfg.ramp_length_m + cfg.approach_length_m

        # Title
        svg.add_text(
            0, approach_top + 35,
            "GRADE-SEPARATED DIAMOND INTERCHANGE",
            Style(stroke="#333333", font_size=14),
        )
        svg.add_text(
            0, approach_top + 23,
            "Freeway (horizontal) at grade, Arterial bridge (vertical) above",
            Style(stroke="#666666", font_size=9),
        )

        # Freeway label
        svg.add_text(ext - 40, half_fw + 8, "FREEWAY",
                     Style(stroke="#333333", font_size=9))

        # Arterial label
        svg.add_text(
            cfg.arterial_width_m / 2 + 12, approach_top - 20, "ARTERIAL",
            Style(stroke="#333333", font_size=9), rotation=-90,
        )

        # Signal phase note
        if cfg.include_signals:
            svg.add_text(
                -ext + 30, -half_fw - 20,
                "2 signal phases per ramp terminal  |  16 conflict points",
                Style(stroke="#555555", font_size=8),
            )

        # Compass
        svg.add_compass(ext - 20, approach_top + 25, size=18)

        # Scale bar
        svg.add_scale_bar(-ext + 10, -half_fw - 35, length_m=50)

        svg.end_group()
