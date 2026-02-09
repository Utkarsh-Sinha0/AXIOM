"""
AXIOM Urban V4.0 - Staggered Junction Generator

Generates parametric SVG visualizations for staggered (offset)
intersection designs.  A staggered junction has two side roads
joining a main arterial from opposite sides, offset longitudinally
by *stagger_offset_m*.

Key features:
- Reduces simultaneous conflict movements compared to a crossroad
- Left-turning traffic enters through a short link section
- Suited to constrained urban corridors with moderate side-road volumes
- Each sub-junction can be signalised independently or coordinated

Typical conflict points ≈ 18; 3-phase signal operation per sub-junction.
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
class StaggeredConfig:
    """Configuration for staggered junction generation."""

    # Road widths (kerb-to-kerb)
    main_road_width_m: float = 20.0
    side_road_width_m: float = 12.0

    # Stagger geometry
    stagger_offset_m: float = 40.0  # longitudinal offset between the two T-junctions
    approach_length_m: float = 100.0  # visible approach length for each arm

    # Lane dimensions
    lane_width_m: float = 3.5
    median_width_m: float = 4.0

    # Optional features
    include_signals: bool = True
    include_dimensions: bool = True

    # Visual settings
    scale: float = 2.0
    canvas_width: int = 1100
    canvas_height: int = 800

    # Driving side
    traffic_side: str = "left"  # "left" (LHT / India, UK) or "right" (RHT)


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------

@dataclass
class StaggeredResult:
    """Result from staggered junction generation."""

    success: bool
    svg: str
    config: StaggeredConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class StaggeredJunctionGenerator:
    """
    Generator for offset / staggered intersection layouts.

    Layout (plan view, traffic_side="left"):

        North side-road              South side-road
             |                             |
    ─────────┤           main road         ├─────────
    ─────────┤  ←  stagger_offset_m  →     ├─────────
             |                             |

    The two T-junctions are separated along the main-road axis.

    Usage:
        gen = StaggeredJunctionGenerator()
        result = gen.generate(stagger_offset_m=50)
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: StaggeredConfig | None = None

    def generate(
        self,
        main_road_width_m: float = 20.0,
        side_road_width_m: float = 12.0,
        stagger_offset_m: float = 40.0,
        include_dimensions: bool = True,
        record_primitives: bool = False,
        **kwargs: Any,
    ) -> StaggeredResult:
        """
        Generate a staggered junction SVG.

        Args:
            main_road_width_m: Full kerb-to-kerb width of the main road.
            side_road_width_m: Full kerb-to-kerb width of each side road.
            stagger_offset_m: Longitudinal offset between the two T-junctions.
            include_dimensions: Whether to render dimension annotations.
            record_primitives: If True, collect raw primitive data.
            **kwargs: Additional fields forwarded to StaggeredConfig.

        Returns:
            StaggeredResult with SVG string and metadata.
        """
        try:
            self.config = StaggeredConfig(
                main_road_width_m=main_road_width_m,
                side_road_width_m=side_road_width_m,
                stagger_offset_m=stagger_offset_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(StaggeredConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#E8E8E8",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            # Draw layers back-to-front
            self._draw_main_road()
            self._draw_median()
            self._draw_side_roads()
            self._draw_turning_bays()
            self._draw_lane_markings()
            self._draw_stop_lines()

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

            return StaggeredResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "Staggered Junction",
                    "main_road_width_m": cfg.main_road_width_m,
                    "side_road_width_m": cfg.side_road_width_m,
                    "stagger_offset_m": cfg.stagger_offset_m,
                    "conflict_points": 18,
                    "signal_phases": 3,
                    "traffic_side": cfg.traffic_side,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return StaggeredResult(
                success=False,
                svg="",
                config=self.config or StaggeredConfig(),
                error=str(exc),
            )

    # -- internal helpers -------------------------------------------------

    def _half_main(self) -> float:
        """Half-width of the main road including median."""
        cfg = self.config
        return cfg.main_road_width_m / 2

    def _half_ext(self) -> float:
        """Half the total visible corridor length."""
        cfg = self.config
        return cfg.approach_length_m + cfg.stagger_offset_m / 2 + cfg.side_road_width_m

    def _junc_x_left(self) -> float:
        """X-centre of the left (west) sub-junction."""
        return -self.config.stagger_offset_m / 2

    def _junc_x_right(self) -> float:
        """X-centre of the right (east) sub-junction."""
        return self.config.stagger_offset_m / 2

    # -- drawing methods --------------------------------------------------

    def _draw_main_road(self) -> None:
        """Draw the main east-west road surface."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("main_road")

        half_w = self._half_main()
        half_l = self._half_ext()

        # Pavement surface
        svg.add_rect(-half_l, -half_w, half_l * 2, half_w * 2, style=RoadStyles.PAVEMENT)

        # Edge lines (white, solid)
        svg.add_line(-half_l, half_w, half_l, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(-half_l, -half_w, half_l, -half_w, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_median(self) -> None:
        """Draw the central median strip along the main road."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("median")

        half_m = cfg.median_width_m / 2
        half_l = self._half_ext()

        # Full-length median
        svg.add_rect(-half_l, -half_m, half_l * 2, cfg.median_width_m, style=RoadStyles.ISLAND)

        # Median breaks at each sub-junction to allow turning traffic
        break_half = cfg.side_road_width_m / 2 + 3
        for jx in [self._junc_x_left(), self._junc_x_right()]:
            svg.add_rect(
                jx - break_half, -half_m,
                break_half * 2, cfg.median_width_m,
                style=Style(fill="#666666", stroke="none"),
            )

        svg.end_group()

    def _draw_side_roads(self) -> None:
        """Draw two side roads from opposite sides, staggered longitudinally."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("side_roads")

        half_main = self._half_main()
        half_sw = cfg.side_road_width_m / 2
        side_length = cfg.approach_length_m * 0.55

        # ---- Left (west) sub-junction: side road from the NORTH ----
        jx_l = self._junc_x_left()
        svg.add_rect(
            jx_l - half_sw, half_main,
            cfg.side_road_width_m, side_length,
            style=RoadStyles.PAVEMENT,
        )
        # Edge lines
        svg.add_line(jx_l - half_sw, half_main, jx_l - half_sw, half_main + side_length,
                     style=RoadStyles.EDGE_LINE)
        svg.add_line(jx_l + half_sw, half_main, jx_l + half_sw, half_main + side_length,
                     style=RoadStyles.EDGE_LINE)
        # Center line
        svg.add_line(jx_l, half_main, jx_l, half_main + side_length,
                     style=RoadStyles.CENTER_LINE)

        # ---- Right (east) sub-junction: side road from the SOUTH ----
        jx_r = self._junc_x_right()
        svg.add_rect(
            jx_r - half_sw, -half_main - side_length,
            cfg.side_road_width_m, side_length,
            style=RoadStyles.PAVEMENT,
        )
        # Edge lines
        svg.add_line(jx_r - half_sw, -half_main, jx_r - half_sw, -half_main - side_length,
                     style=RoadStyles.EDGE_LINE)
        svg.add_line(jx_r + half_sw, -half_main, jx_r + half_sw, -half_main - side_length,
                     style=RoadStyles.EDGE_LINE)
        # Center line
        svg.add_line(jx_r, -half_main, jx_r, -half_main - side_length,
                     style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_turning_bays(self) -> None:
        """Draw sheltered right-turn (or left-turn) bays at each sub-junction."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("turning_bays")

        half_main = self._half_main()
        half_m = cfg.median_width_m / 2
        bay_length = cfg.side_road_width_m + 6
        bay_width = cfg.lane_width_m
        bay_style = Style(fill="#5A5A5A", stroke="#444444", stroke_width=0.8)

        # At left sub-junction: turning bay on median side, eastbound traffic
        jx_l = self._junc_x_left()
        svg.add_rect(
            jx_l - bay_length / 2, half_m,
            bay_length, bay_width,
            style=bay_style,
        )
        # Taper lines for the turning bay
        taper = 8
        svg.add_line(jx_l - bay_length / 2, half_m + bay_width,
                     jx_l - bay_length / 2 - taper, half_m,
                     style=RoadStyles.EDGE_LINE)
        svg.add_line(jx_l + bay_length / 2, half_m + bay_width,
                     jx_l + bay_length / 2 + taper, half_m,
                     style=RoadStyles.EDGE_LINE)

        # At right sub-junction: turning bay on median side, westbound traffic
        jx_r = self._junc_x_right()
        svg.add_rect(
            jx_r - bay_length / 2, -half_m - bay_width,
            bay_length, bay_width,
            style=bay_style,
        )
        svg.add_line(jx_r - bay_length / 2, -half_m - bay_width,
                     jx_r - bay_length / 2 - taper, -half_m,
                     style=RoadStyles.EDGE_LINE)
        svg.add_line(jx_r + bay_length / 2, -half_m - bay_width,
                     jx_r + bay_length / 2 + taper, -half_m,
                     style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw lane lines on the main road and centre lines."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_l = self._half_ext()
        half_main = self._half_main()
        half_m = cfg.median_width_m / 2

        # Eastbound (positive Y half) lane markings
        num_eb_lanes = max(1, int((half_main - half_m) / cfg.lane_width_m))
        for lane in range(1, num_eb_lanes):
            y = half_m + lane * cfg.lane_width_m
            if y < half_main:
                svg.add_line(-half_l, y, half_l, y, style=RoadStyles.LANE_LINE)

        # Westbound (negative Y half) lane markings
        for lane in range(1, num_eb_lanes):
            y = -(half_m + lane * cfg.lane_width_m)
            if y > -half_main:
                svg.add_line(-half_l, y, half_l, y, style=RoadStyles.LANE_LINE)

        # Double yellow centre line on main road (outside median)
        for offset in [-0.5, 0.5]:
            svg.add_line(-half_l, half_m + offset, half_l, half_m + offset,
                         style=RoadStyles.CENTER_LINE)
            svg.add_line(-half_l, -half_m + offset, half_l, -half_m + offset,
                         style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_stop_lines(self) -> None:
        """Draw stop lines at each sub-junction approach."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("stop_lines")

        half_main = self._half_main()
        half_m = cfg.median_width_m / 2
        half_sw = cfg.side_road_width_m / 2
        stop_offset = half_sw + 4  # Stop line slightly before junction

        # ---- Left (west) sub-junction ----
        jx_l = self._junc_x_left()
        # Stop line on side road approach (from north)
        svg.add_line(jx_l - half_sw + 1, half_main + 2,
                     jx_l + half_sw - 1, half_main + 2,
                     style=RoadStyles.STOP_LINE)
        # Stop lines on main road approaches (E-W)
        svg.add_line(jx_l - stop_offset, half_m,
                     jx_l - stop_offset, half_main,
                     style=RoadStyles.STOP_LINE)
        svg.add_line(jx_l + stop_offset, -half_main,
                     jx_l + stop_offset, -half_m,
                     style=RoadStyles.STOP_LINE)

        # ---- Right (east) sub-junction ----
        jx_r = self._junc_x_right()
        # Stop line on side road approach (from south)
        svg.add_line(jx_r - half_sw + 1, -half_main - 2,
                     jx_r + half_sw - 1, -half_main - 2,
                     style=RoadStyles.STOP_LINE)
        # Stop lines on main road approaches (E-W)
        svg.add_line(jx_r - stop_offset, half_m,
                     jx_r - stop_offset, half_main,
                     style=RoadStyles.STOP_LINE)
        svg.add_line(jx_r + stop_offset, -half_main,
                     jx_r + stop_offset, -half_m,
                     style=RoadStyles.STOP_LINE)

        svg.end_group()

    def _draw_signals(self) -> None:
        """Draw traffic signal heads at each sub-junction."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_main = self._half_main()
        half_sw = cfg.side_road_width_m / 2
        sig_offset = 4  # Distance from road edge to signal

        for jx, side_y_sign in [
            (self._junc_x_left(), 1),    # North arm
            (self._junc_x_right(), -1),  # South arm
        ]:
            # Four signal positions around the T-junction
            positions = [
                (jx - half_sw - sig_offset, half_main * side_y_sign + side_y_sign * sig_offset),
                (jx + half_sw + sig_offset, half_main * side_y_sign + side_y_sign * sig_offset),
                (jx - half_sw - sig_offset, -half_main * side_y_sign * 0.5),
                (jx + half_sw + sig_offset, -half_main * side_y_sign * 0.5),
            ]

            for sx, sy in positions:
                # Signal pole
                svg.add_circle(sx, sy, 2.5, style=Style(fill="#333333", stroke="none"))
                # Three-aspect head
                for idx, clr_style in enumerate(
                    [RoadStyles.SIGNAL_RED, RoadStyles.SIGNAL_YELLOW, RoadStyles.SIGNAL_GREEN]
                ):
                    svg.add_circle(sx, sy + (idx - 1) * 2.2, 0.9, style=clr_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_main = self._half_main()
        jx_l = self._junc_x_left()
        jx_r = self._junc_x_right()

        # Stagger offset dimension
        svg.add_dimension(
            jx_l, half_main + 30,
            jx_r, half_main + 30,
            f"Stagger: {cfg.stagger_offset_m}m",
            offset=10,
        )

        # Main road width dimension
        half_l = self._half_ext()
        svg.add_dimension(
            -half_l + 5, -half_main,
            -half_l + 5, half_main,
            f"{cfg.main_road_width_m}m",
            offset=12,
        )

        # Side road width dimension (north arm)
        half_sw = cfg.side_road_width_m / 2
        svg.add_dimension(
            jx_l - half_sw, half_main + 25,
            jx_l + half_sw, half_main + 25,
            f"{cfg.side_road_width_m}m",
            offset=8,
        )

        # Lane width callout
        svg.add_text(
            half_l - 20, -half_main - 18,
            f"Lane width: {cfg.lane_width_m}m",
            Style(stroke="#555555", font_size=8),
        )
        svg.add_text(
            half_l - 20, -half_main - 28,
            f"Median: {cfg.median_width_m}m",
            Style(stroke="#555555", font_size=8),
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, compass, scale bar, and legend."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_main = self._half_main()
        half_l = self._half_ext()

        # Title
        svg.add_text(
            0, half_main + 55,
            "STAGGERED JUNCTION (OFFSET INTERSECTION)",
            Style(stroke="#333333", font_size=14),
        )
        svg.add_text(
            0, half_main + 43,
            "Two T-junctions offset along the main arterial to reduce simultaneous conflicts.",
            Style(stroke="#666666", font_size=9),
        )

        # Traffic direction arrows on main road
        arrow_style = Style(stroke="#FFFFFF", stroke_width=1.2)
        half_m = cfg.median_width_m / 2
        eb_y = (half_m + half_main) / 2  # eastbound lane centre
        wb_y = -(half_m + half_main) / 2  # westbound lane centre

        # Eastbound arrows
        for ax in [-60, 0, 60]:
            svg.add_arrow(ax - 8, eb_y, ax + 8, eb_y, head_size=5, style=arrow_style)
        # Westbound arrows
        for ax in [-60, 0, 60]:
            svg.add_arrow(ax + 8, wb_y, ax - 8, wb_y, head_size=5, style=arrow_style)

        # North arrow + scale bar
        svg.add_compass(half_l - 15, half_main + 50, size=18)
        svg.add_scale_bar(-half_l + 10, -half_main - 45, length_m=50)

        # Legend
        legend_x = -half_l + 10
        legend_y = half_main + 35
        svg.add_text(legend_x, legend_y,
                     f"Traffic: {'LHT' if cfg.traffic_side == 'left' else 'RHT'}",
                     Style(stroke="#333333", font_size=9, text_anchor="start"))
        svg.add_text(legend_x, legend_y - 11,
                     f"Main road: {cfg.main_road_width_m}m  |  Side road: {cfg.side_road_width_m}m",
                     Style(stroke="#333333", font_size=9, text_anchor="start"))

        svg.end_group()
