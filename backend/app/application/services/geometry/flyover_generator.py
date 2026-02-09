"""
AXIOM Urban V4.0 - Flyover Generator

Generates parametric SVG plan-view visualizations for grade-separated
flyover structures with approach ramps.

A flyover carries through-traffic on an elevated deck above an at-grade
main road, with on/off ramps that merge/diverge via tapered gore areas.

Key features:
- Elevated flyover deck shown with shadow offset (plan view convention)
- On-ramp and off-ramp with merge tapers and gore markings
- Pier positions rendered as circles at regular spacing
- Lane markings on both the ground-level road and the flyover deck
- Dimension annotations for flyover length, pier spacing, ramp lengths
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
class FlyoverConfig:
    """Configuration for flyover generation."""

    # Road geometry
    main_road_width_m: float = 22.0
    flyover_width_m: float = 14.0
    flyover_length_m: float = 300.0
    ramp_length_m: float = 150.0
    ramp_width_m: float = 7.0
    pier_spacing_m: float = 30.0
    approach_length_m: float = 100.0
    lane_width_m: float = 3.5

    # Features
    include_dimensions: bool = True

    # Visual settings
    scale: float = 1.2
    canvas_width: int = 1200
    canvas_height: int = 600


@dataclass
class FlyoverResult:
    """Result from flyover generation."""

    success: bool
    svg: str
    config: FlyoverConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class FlyoverGenerator:
    """
    Generator for grade-separated flyover layouts (plan view).

    The plan view shows the main road at ground level running horizontally,
    with the flyover deck drawn slightly offset (shadow convention) to
    indicate elevation.  On-ramp and off-ramp connect the ground road to
    the flyover with merge tapers and gore areas.

    Usage:
        gen = FlyoverGenerator()
        result = gen.generate(flyover_length_m=300, ramp_length_m=150)
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: FlyoverConfig | None = None

    def generate(
        self,
        flyover_length_m: float = 300.0,
        ramp_length_m: float = 150.0,
        include_dimensions: bool = True,
        record_primitives: bool = False,
        **kwargs: Any,
    ) -> FlyoverResult:
        """
        Generate a flyover layout SVG.

        Args:
            flyover_length_m: Total flyover deck length.
            ramp_length_m: Length of each on/off ramp.
            include_dimensions: Include dimension annotations.
            record_primitives: Record drawing primitives in metadata.
            **kwargs: Additional FlyoverConfig fields.

        Returns:
            FlyoverResult with SVG string and metadata.
        """
        try:
            self.config = FlyoverConfig(
                flyover_length_m=flyover_length_m,
                ramp_length_m=ramp_length_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(FlyoverConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#E8E8E8",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            # Draw back-to-front for correct layering
            self._draw_main_road()
            self._draw_ramps()
            self._draw_flyover_shadow()
            self._draw_flyover_deck()
            self._draw_piers()
            self._draw_ground_lane_markings()
            self._draw_flyover_lane_markings()
            self._draw_ramp_markings()
            self._draw_merge_arrows()

            if cfg.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            pier_count = max(1, int(cfg.flyover_length_m / cfg.pier_spacing_m) + 1)

            return FlyoverResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "Flyover",
                    "levels": 2,
                    "pier_count": pier_count,
                    "ramp_count": 2,
                    "dimensions": {
                        "flyover_length_m": cfg.flyover_length_m,
                        "flyover_width_m": cfg.flyover_width_m,
                        "main_road_width_m": cfg.main_road_width_m,
                        "ramp_length_m": cfg.ramp_length_m,
                        "pier_spacing_m": cfg.pier_spacing_m,
                    },
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return FlyoverResult(
                success=False,
                svg="",
                config=self.config or FlyoverConfig(),
                error=str(exc),
            )

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_main_road(self) -> None:
        """Draw the at-grade main road surface running horizontally."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("main_road")

        half_road_w = cfg.main_road_width_m / 2
        total_length = cfg.flyover_length_m + 2 * cfg.approach_length_m
        half_len = total_length / 2

        # Road surface
        svg.add_rect(
            -half_len,
            -half_road_w,
            total_length,
            cfg.main_road_width_m,
            style=RoadStyles.ASPHALT,
        )

        svg.end_group()

    def _draw_ramps(self) -> None:
        """Draw on-ramp (left) and off-ramp (right) with merge tapers."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("ramps")

        half_fly = cfg.flyover_length_m / 2
        half_road_w = cfg.main_road_width_m / 2
        half_ramp_w = cfg.ramp_width_m / 2
        taper_len = cfg.ramp_length_m * 0.3  # taper portion of ramp

        ramp_style = Style(fill="#6B6B6B", stroke="#444444", stroke_width=1)

        # ---- On-ramp (left side, merges onto flyover going right) ----
        # Starts at ground level at the left, curves up to meet flyover
        on_start_x = -half_fly - cfg.ramp_length_m
        on_end_x = -half_fly + taper_len
        # Ramp sits on the upper side of the road
        ramp_y_bottom = half_road_w
        ramp_y_top = half_road_w + cfg.ramp_width_m

        # Taper widens into main road
        gore_x = -half_fly  # gore nose
        pts_on = [
            (on_start_x, ramp_y_bottom + half_ramp_w - half_ramp_w * 0.3),
            (on_start_x, ramp_y_top - half_ramp_w * 0.3),
            (gore_x, ramp_y_top),
            (on_end_x, half_road_w),  # merges flush
            (on_end_x, half_road_w - cfg.ramp_width_m * 0.5),
            (gore_x, ramp_y_bottom),
        ]
        svg.add_polyline(pts_on, ramp_style, closed=True)

        # ---- Off-ramp (right side, diverges from flyover) ----
        off_end_x = half_fly + cfg.ramp_length_m
        off_start_x = half_fly - taper_len
        gore_x_r = half_fly

        pts_off = [
            (off_start_x, half_road_w),
            (gore_x_r, ramp_y_top),
            (off_end_x, ramp_y_top - half_ramp_w * 0.3),
            (off_end_x, ramp_y_bottom + half_ramp_w - half_ramp_w * 0.3),
            (gore_x_r, ramp_y_bottom),
            (off_start_x, half_road_w - cfg.ramp_width_m * 0.5),
        ]
        svg.add_polyline(pts_off, ramp_style, closed=True)

        svg.end_group()

    def _draw_flyover_shadow(self) -> None:
        """Draw a shadow rectangle beneath the flyover to show elevation."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("flyover_shadow")

        half_fly = cfg.flyover_length_m / 2
        half_fw = cfg.flyover_width_m / 2
        shadow_dx = 4
        shadow_dy = -4

        svg.add_rect(
            -half_fly + shadow_dx,
            -half_fw + shadow_dy,
            cfg.flyover_length_m,
            cfg.flyover_width_m,
            style=Style(fill="#888888", stroke="none", opacity=0.35),
        )

        svg.end_group()

    def _draw_flyover_deck(self) -> None:
        """Draw the elevated flyover deck."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("flyover_deck")

        half_fly = cfg.flyover_length_m / 2
        half_fw = cfg.flyover_width_m / 2

        # Deck surface
        svg.add_rect(
            -half_fly,
            -half_fw,
            cfg.flyover_length_m,
            cfg.flyover_width_m,
            style=Style(fill="#555555", stroke="#333333", stroke_width=2),
        )

        # Barrier walls (top and bottom edges of deck)
        barrier = Style(stroke="#AAAAAA", stroke_width=2.5, fill="none")
        svg.add_line(-half_fly, half_fw, half_fly, half_fw, style=barrier)
        svg.add_line(-half_fly, -half_fw, half_fly, -half_fw, style=barrier)

        svg.end_group()

    def _draw_piers(self) -> None:
        """Draw pier positions as circles along the flyover centerline."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("piers")

        half_fly = cfg.flyover_length_m / 2
        pier_count = max(1, int(cfg.flyover_length_m / cfg.pier_spacing_m) + 1)
        pier_style = Style(fill="#999999", stroke="#666666", stroke_width=1.5)
        pier_radius = 2.5  # meters

        for i in range(pier_count):
            px = -half_fly + i * cfg.pier_spacing_m
            if px > half_fly + 0.1:
                break
            # Two piers per cross-section (left and right of center)
            for py_sign in [1, -1]:
                py = py_sign * (cfg.flyover_width_m / 2 + 3)
                svg.add_circle(px, py, pier_radius, style=pier_style)

        svg.end_group()

    def _draw_ground_lane_markings(self) -> None:
        """Draw lane markings on the at-grade main road."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("ground_markings")

        half_road_w = cfg.main_road_width_m / 2
        total_length = cfg.flyover_length_m + 2 * cfg.approach_length_m
        half_len = total_length / 2

        # Edge lines
        svg.add_line(-half_len, half_road_w, half_len, half_road_w,
                     style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_len, -half_road_w, half_len, -half_road_w,
                     style=RoadStyles.EDGE_LINE)

        # Center line (yellow double)
        for off in [-0.5, 0.5]:
            svg.add_line(-half_len, off, half_len, off,
                         style=RoadStyles.CENTER_LINE)

        # Dashed lane lines
        num_lanes_half = max(1, int(half_road_w / cfg.lane_width_m))
        for direction in [1, -1]:
            for lane_i in range(1, num_lanes_half):
                y = direction * lane_i * cfg.lane_width_m
                if abs(y) < half_road_w - 0.1:
                    svg.add_line(-half_len, y, half_len, y,
                                 style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_flyover_lane_markings(self) -> None:
        """Draw lane markings on the flyover deck."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("flyover_markings")

        half_fly = cfg.flyover_length_m / 2
        half_fw = cfg.flyover_width_m / 2
        inset = 3  # keep markings away from barrier walls

        # Center line
        svg.add_line(-half_fly + inset, 0, half_fly - inset, 0,
                     style=RoadStyles.CENTER_LINE)

        # Lane lines within each direction
        num_lanes_half = max(1, int(half_fw / cfg.lane_width_m))
        for direction in [1, -1]:
            for lane_i in range(1, num_lanes_half):
                y = direction * lane_i * cfg.lane_width_m
                if abs(y) < half_fw - 0.5:
                    svg.add_line(-half_fly + inset, y, half_fly - inset, y,
                                 style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_ramp_markings(self) -> None:
        """Draw gore striping at ramp noses."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("gore_markings")

        half_fly = cfg.flyover_length_m / 2
        half_road_w = cfg.main_road_width_m / 2
        gore_style = Style(
            stroke="#FFFFFF",
            stroke_width=1.5,
            fill="none",
            stroke_dasharray="4,3",
        )

        # On-ramp gore (left)
        gore_x = -half_fly
        gore_len = 15
        for i in range(5):
            gx = gore_x + i * 3
            svg.add_line(
                gx, half_road_w,
                gx + gore_len * 0.15, half_road_w + cfg.ramp_width_m * 0.5,
                style=gore_style,
            )

        # Off-ramp gore (right)
        gore_x_r = half_fly
        for i in range(5):
            gx = gore_x_r - i * 3
            svg.add_line(
                gx, half_road_w,
                gx - gore_len * 0.15, half_road_w + cfg.ramp_width_m * 0.5,
                style=gore_style,
            )

        svg.end_group()

    def _draw_merge_arrows(self) -> None:
        """Draw directional arrows on ramps indicating traffic flow."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("merge_arrows")

        half_fly = cfg.flyover_length_m / 2
        half_road_w = cfg.main_road_width_m / 2
        arrow_style = Style(stroke="#FFFFFF", stroke_width=1.5, fill="none")
        arrow_y = half_road_w + cfg.ramp_width_m * 0.35

        # On-ramp arrows (pointing right / toward flyover)
        for i in range(3):
            ax = -half_fly - cfg.ramp_length_m * 0.7 + i * 20
            svg.add_arrow(ax, arrow_y, ax + 10, arrow_y,
                          head_size=6, style=arrow_style)

        # Off-ramp arrows (pointing right / away from flyover)
        for i in range(3):
            ax = half_fly + cfg.ramp_length_m * 0.2 + i * 20
            svg.add_arrow(ax, arrow_y, ax + 10, arrow_y,
                          head_size=6, style=arrow_style)

        # Flyover through-arrows
        arrow_deck_style = Style(stroke="#FFFFFF", stroke_width=1.2, fill="none")
        for i in range(4):
            ax = -half_fly + 30 + i * (cfg.flyover_length_m - 60) / 3
            for dy in [cfg.lane_width_m, -cfg.lane_width_m]:
                svg.add_arrow(ax, dy, ax + 12, dy,
                              head_size=5, style=arrow_deck_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_fly = cfg.flyover_length_m / 2
        half_road_w = cfg.main_road_width_m / 2
        dim_y = -half_road_w - 15

        # Flyover length
        svg.add_dimension(
            -half_fly, dim_y,
            half_fly, dim_y,
            f"Flyover: {cfg.flyover_length_m:.0f}m",
            offset=10,
        )

        # Pier spacing (sample between first two piers)
        if cfg.pier_spacing_m < cfg.flyover_length_m:
            pier_y = -(cfg.flyover_width_m / 2 + 3) - 8
            svg.add_dimension(
                -half_fly, pier_y,
                -half_fly + cfg.pier_spacing_m, pier_y,
                f"Pier sp.: {cfg.pier_spacing_m:.0f}m",
                offset=8,
            )

        # On-ramp length
        ramp_dim_y = half_road_w + cfg.ramp_width_m + 10
        svg.add_dimension(
            -half_fly - cfg.ramp_length_m, ramp_dim_y,
            -half_fly, ramp_dim_y,
            f"Ramp: {cfg.ramp_length_m:.0f}m",
            offset=8,
        )

        # Off-ramp length
        svg.add_dimension(
            half_fly, ramp_dim_y,
            half_fly + cfg.ramp_length_m, ramp_dim_y,
            f"Ramp: {cfg.ramp_length_m:.0f}m",
            offset=8,
        )

        # Road width (vertical)
        width_dim_x = -half_fly - cfg.ramp_length_m - 20
        svg.add_dimension(
            width_dim_x, -half_road_w,
            width_dim_x, half_road_w,
            f"Road: {cfg.main_road_width_m:.0f}m",
            offset=10,
        )

        # Flyover width (vertical)
        fw_dim_x = half_fly + cfg.ramp_length_m + 20
        svg.add_dimension(
            fw_dim_x, -cfg.flyover_width_m / 2,
            fw_dim_x, cfg.flyover_width_m / 2,
            f"F/O: {cfg.flyover_width_m:.0f}m",
            offset=10,
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, compass, scale bar, and legend."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_road_w = cfg.main_road_width_m / 2
        half_fly = cfg.flyover_length_m / 2

        # Title
        svg.add_text(
            0, half_road_w + cfg.ramp_width_m + 45,
            "GRADE-SEPARATED FLYOVER WITH RAMPS",
            Style(stroke="#333333", font_size=14),
        )
        svg.add_text(
            0, half_road_w + cfg.ramp_width_m + 33,
            "Plan View — Elevated deck shown with shadow offset",
            Style(stroke="#666666", font_size=9),
        )

        # Flyover label on deck
        svg.add_text(0, 0, "FLYOVER DECK (ELEVATED)",
                     Style(stroke="#FFFFFF", font_size=9))

        # Ramp labels
        svg.add_text(
            -half_fly - cfg.ramp_length_m / 2,
            half_road_w + cfg.ramp_width_m * 0.7,
            "ON-RAMP",
            Style(stroke="#FFFFFF", font_size=8),
        )
        svg.add_text(
            half_fly + cfg.ramp_length_m / 2,
            half_road_w + cfg.ramp_width_m * 0.7,
            "OFF-RAMP",
            Style(stroke="#FFFFFF", font_size=8),
        )

        # Traffic flow arrow along main road
        flow_y = -half_road_w - 8
        svg.add_arrow(-half_fly, flow_y, half_fly, flow_y,
                       head_size=8,
                       style=Style(stroke="#666666", stroke_width=1))
        svg.add_text(0, flow_y - 4, "Traffic Flow",
                     Style(stroke="#666666", font_size=8))

        # Compass
        svg.add_compass(
            half_fly + cfg.ramp_length_m + 30,
            half_road_w + cfg.ramp_width_m + 35,
            size=18,
        )

        # Scale bar
        svg.add_scale_bar(
            -half_fly - cfg.approach_length_m,
            -half_road_w - 40,
            length_m=50,
        )

        svg.end_group()
