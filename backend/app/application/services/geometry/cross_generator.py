"""
AXIOM Urban V4.0 - Cross Junction Generator

Generates parametric SVG visualizations for standard 4-arm signalised
cross junctions.

Key features:
- 4-arm intersection with main road (N-S) and cross road (E-W)
- Lane markings, centre medians, turning bays
- Stop lines, crosswalks (zebra pattern), signal posts at corners
- Lane arrows (through, left-turn, right-turn)
- Dimension annotations showing road widths and junction footprint
- 32 conflict points with 4-phase signal operation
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
class CrossJunctionConfig:
    """Configuration for Cross Junction generation."""

    main_road_width_m: float = 20.0
    cross_road_width_m: float = 16.0
    approach_length_m: float = 120.0
    lane_width_m: float = 3.5
    median_width_m: float = 4.0
    include_signals: bool = True
    include_crosswalks: bool = True
    include_dimensions: bool = True
    scale: float = 2.5
    canvas_width: int = 900
    canvas_height: int = 900
    traffic_side: str = "left"


@dataclass
class CrossJunctionResult:
    """Result from Cross Junction generation."""

    success: bool
    svg: str
    config: CrossJunctionConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class CrossJunctionGenerator:
    """Generator for standard 4-arm signalised cross junction layouts."""

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: CrossJunctionConfig | None = None

    # -- public API ---------------------------------------------------------

    def generate(
        self,
        main_road_width_m: float = 20.0,
        cross_road_width_m: float = 16.0,
        include_dimensions: bool = True,
        record_primitives: bool = True,
        **kwargs: Any,
    ) -> CrossJunctionResult:
        try:
            self.config = CrossJunctionConfig(
                main_road_width_m=main_road_width_m,
                cross_road_width_m=cross_road_width_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(CrossJunctionConfig, k)},
            )
            cfg = self.config

            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#E8E8E8",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            self._draw_road_surfaces()
            self._draw_intersection_box()
            self._draw_medians()
            self._draw_lane_markings()
            self._draw_stop_lines()
            self._draw_turning_bays()
            self._draw_lane_arrows()

            if cfg.include_crosswalks:
                self._draw_crosswalks()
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

            footprint_x = cfg.main_road_width_m
            footprint_y = cfg.cross_road_width_m

            return CrossJunctionResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "Cross Junction",
                    "conflict_points": 32,
                    "signal_phases": 4,
                    "main_road_width_m": cfg.main_road_width_m,
                    "cross_road_width_m": cfg.cross_road_width_m,
                    "junction_footprint_m": f"{footprint_x:.0f} x {footprint_y:.0f}",
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return CrossJunctionResult(
                success=False,
                svg="",
                config=self.config or CrossJunctionConfig(),
                error=str(exc),
            )

    # -- geometry helpers ---------------------------------------------------

    def _carriageway_width(self, road_width: float) -> float:
        """Width of one carriageway (one direction of travel)."""
        return (road_width - self.config.median_width_m) / 2

    def _lane_count(self, road_width: float) -> int:
        """Number of lanes fitting within one carriageway."""
        cw = self._carriageway_width(road_width)
        return max(1, int(cw / self.config.lane_width_m))

    # -- drawing helpers ----------------------------------------------------

    def _draw_road_surfaces(self) -> None:
        """Draw pavement and edge lines for both roads."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("road_surfaces")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        app = cfg.approach_length_m

        # Main road (N-S) pavement
        svg.add_rect(
            -half_main, -app,
            cfg.main_road_width_m, app * 2,
            style=RoadStyles.PAVEMENT,
        )
        # Cross road (E-W) pavement
        svg.add_rect(
            -app, -half_cross,
            app * 2, cfg.cross_road_width_m,
            style=RoadStyles.PAVEMENT,
        )

        # Edge lines — main road
        svg.add_line(-half_main, -app, -half_main, app, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_main, -app, half_main, app, style=RoadStyles.EDGE_LINE)

        # Edge lines — cross road
        svg.add_line(-app, half_cross, app, half_cross, style=RoadStyles.EDGE_LINE)
        svg.add_line(-app, -half_cross, app, -half_cross, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_intersection_box(self) -> None:
        """Darker pavement at the intersection area."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("intersection_box")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2

        svg.add_rect(
            -half_main, -half_cross,
            cfg.main_road_width_m, cfg.cross_road_width_m,
            style=Style(fill="#555555", stroke="none"),
        )

        svg.end_group()

    def _draw_medians(self) -> None:
        """Draw centre medians on each approach arm and yellow centre lines."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("medians")

        half_med = cfg.median_width_m / 2
        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        app = cfg.approach_length_m
        gap = 2.0  # clearance from intersection edge

        # N-S medians
        svg.add_rect(
            -half_med, half_cross + gap,
            cfg.median_width_m, app - half_cross - gap,
            style=RoadStyles.MEDIAN,
        )
        svg.add_rect(
            -half_med, -app,
            cfg.median_width_m, app - half_cross - gap,
            style=RoadStyles.MEDIAN,
        )

        # E-W medians
        svg.add_rect(
            half_main + gap, -half_med,
            app - half_main - gap, cfg.median_width_m,
            style=RoadStyles.MEDIAN,
        )
        svg.add_rect(
            -app, -half_med,
            app - half_main - gap, cfg.median_width_m,
            style=RoadStyles.MEDIAN,
        )

        # Yellow centre lines on each arm
        svg.add_line(0, half_cross + gap, 0, app, style=RoadStyles.CENTER_LINE)
        svg.add_line(0, -half_cross - gap, 0, -app, style=RoadStyles.CENTER_LINE)
        svg.add_line(half_main + gap, 0, app, 0, style=RoadStyles.CENTER_LINE)
        svg.add_line(-half_main - gap, 0, -app, 0, style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw dashed lane lines within each carriageway."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        half_med = cfg.median_width_m / 2
        app = cfg.approach_length_m
        lw = cfg.lane_width_m
        gap = 3.0

        main_lanes = self._lane_count(cfg.main_road_width_m)
        cross_lanes = self._lane_count(cfg.cross_road_width_m)

        # Main road (N-S) — west carriageway lanes
        for i in range(1, main_lanes):
            x = -half_main + i * lw
            if x < -half_med:
                svg.add_line(x, half_cross + gap, x, app, style=RoadStyles.LANE_LINE)
                svg.add_line(x, -half_cross - gap, x, -app, style=RoadStyles.LANE_LINE)

        # Main road — east carriageway lanes
        for i in range(1, main_lanes):
            x = half_med + i * lw
            if x < half_main:
                svg.add_line(x, half_cross + gap, x, app, style=RoadStyles.LANE_LINE)
                svg.add_line(x, -half_cross - gap, x, -app, style=RoadStyles.LANE_LINE)

        # Cross road (E-W) — south carriageway lanes
        for i in range(1, cross_lanes):
            y = -half_cross + i * lw
            if y < -half_med:
                svg.add_line(half_main + gap, y, app, y, style=RoadStyles.LANE_LINE)
                svg.add_line(-half_main - gap, y, -app, y, style=RoadStyles.LANE_LINE)

        # Cross road — north carriageway lanes
        for i in range(1, cross_lanes):
            y = half_med + i * lw
            if y < half_cross:
                svg.add_line(half_main + gap, y, app, y, style=RoadStyles.LANE_LINE)
                svg.add_line(-half_main - gap, y, -app, y, style=RoadStyles.LANE_LINE)

        svg.end_group()

    def _draw_stop_lines(self) -> None:
        """Draw thick white stop lines on each approach."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("stop_lines")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        half_med = cfg.median_width_m / 2

        # N approach (both carriageways)
        svg.add_line(-half_main, half_cross + 1, -half_med, half_cross + 1, style=RoadStyles.STOP_LINE)
        svg.add_line(half_med, half_cross + 1, half_main, half_cross + 1, style=RoadStyles.STOP_LINE)
        # S approach
        svg.add_line(-half_main, -half_cross - 1, -half_med, -half_cross - 1, style=RoadStyles.STOP_LINE)
        svg.add_line(half_med, -half_cross - 1, half_main, -half_cross - 1, style=RoadStyles.STOP_LINE)
        # E approach
        svg.add_line(half_main + 1, -half_cross, half_main + 1, -half_med, style=RoadStyles.STOP_LINE)
        svg.add_line(half_main + 1, half_med, half_main + 1, half_cross, style=RoadStyles.STOP_LINE)
        # W approach
        svg.add_line(-half_main - 1, -half_cross, -half_main - 1, -half_med, style=RoadStyles.STOP_LINE)
        svg.add_line(-half_main - 1, half_med, -half_main - 1, half_cross, style=RoadStyles.STOP_LINE)

        svg.end_group()

    def _draw_turning_bays(self) -> None:
        """Draw left-turn bay pocket markings near the intersection."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("turning_bays")

        half_med = cfg.median_width_m / 2
        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        bay_length = 15.0
        bay_style = Style(
            stroke="#FFD700", stroke_width=1.5,
            fill="none", stroke_dasharray="6,3",
        )

        # Turning bays on N-S road (taper markings in median area)
        for y_sign in [1, -1]:
            y_base = y_sign * (half_cross + 2)
            y_end = y_sign * (half_cross + 2 + bay_length)
            svg.add_line(-half_med + 0.8, y_end, -half_med + 0.8, y_base, style=bay_style)
            svg.add_line(half_med - 0.8, y_end, half_med - 0.8, y_base, style=bay_style)

        # Turning bays on E-W road
        for x_sign in [1, -1]:
            x_base = x_sign * (half_main + 2)
            x_end = x_sign * (half_main + 2 + bay_length)
            svg.add_line(x_end, -half_med + 0.8, x_base, -half_med + 0.8, style=bay_style)
            svg.add_line(x_end, half_med - 0.8, x_base, half_med - 0.8, style=bay_style)

        svg.end_group()

    def _draw_lane_arrows(self) -> None:
        """Draw directional arrows (through, left-turn, right-turn) on approach lanes."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_arrows")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        half_med = cfg.median_width_m / 2
        lw = cfg.lane_width_m
        arrow_dist = 20.0  # distance back from stop line
        a_len = 4.0  # arrow body length
        arrow_fill = RoadStyles.ARROW
        stem_style = Style(stroke="#FFFFFF", stroke_width=1.5, fill="none")

        def _through(cx: float, cy: float, direction_deg: float) -> None:
            """Filled through-arrow triangle with stem."""
            rad = math.radians(direction_deg)
            perp = rad + math.pi / 2
            tip_x = cx + a_len * math.cos(rad)
            tip_y = cy + a_len * math.sin(rad)
            b1x = cx - a_len * 0.5 * math.cos(rad) + a_len * 0.35 * math.cos(perp)
            b1y = cy - a_len * 0.5 * math.sin(rad) + a_len * 0.35 * math.sin(perp)
            b2x = cx - a_len * 0.5 * math.cos(rad) - a_len * 0.35 * math.cos(perp)
            b2y = cy - a_len * 0.5 * math.sin(rad) - a_len * 0.35 * math.sin(perp)
            svg.add_polyline(
                [(tip_x, tip_y), (b1x, b1y), (b2x, b2y)],
                style=arrow_fill, closed=True,
            )
            tail_x = cx - a_len * 1.0 * math.cos(rad)
            tail_y = cy - a_len * 1.0 * math.sin(rad)
            svg.add_line(cx, cy, tail_x, tail_y, style=stem_style)

        def _left_turn(cx: float, cy: float, direction_deg: float) -> None:
            """Left-turn arrow: stem forward then 90° left with arrowhead."""
            rad = math.radians(direction_deg)
            stem_end_x = cx + a_len * math.cos(rad)
            stem_end_y = cy + a_len * math.sin(rad)
            svg.add_line(cx, cy, stem_end_x, stem_end_y, style=stem_style)
            turn_rad = math.radians(direction_deg + 90)
            t_len = a_len * 0.7
            turn_x = stem_end_x + t_len * math.cos(turn_rad)
            turn_y = stem_end_y + t_len * math.sin(turn_rad)
            svg.add_line(stem_end_x, stem_end_y, turn_x, turn_y, style=stem_style)
            # small arrowhead
            h = a_len * 0.4
            perp = turn_rad + math.pi / 2
            tip_x = turn_x + h * math.cos(turn_rad)
            tip_y = turn_y + h * math.sin(turn_rad)
            b1x = turn_x + h * 0.3 * math.cos(perp)
            b1y = turn_y + h * 0.3 * math.sin(perp)
            b2x = turn_x - h * 0.3 * math.cos(perp)
            b2y = turn_y - h * 0.3 * math.sin(perp)
            svg.add_polyline(
                [(tip_x, tip_y), (b1x, b1y), (b2x, b2y)],
                style=arrow_fill, closed=True,
            )

        def _right_turn(cx: float, cy: float, direction_deg: float) -> None:
            """Right-turn arrow: stem forward then 90° right with arrowhead."""
            rad = math.radians(direction_deg)
            stem_end_x = cx + a_len * math.cos(rad)
            stem_end_y = cy + a_len * math.sin(rad)
            svg.add_line(cx, cy, stem_end_x, stem_end_y, style=stem_style)
            turn_rad = math.radians(direction_deg - 90)
            t_len = a_len * 0.7
            turn_x = stem_end_x + t_len * math.cos(turn_rad)
            turn_y = stem_end_y + t_len * math.sin(turn_rad)
            svg.add_line(stem_end_x, stem_end_y, turn_x, turn_y, style=stem_style)
            h = a_len * 0.4
            perp = turn_rad + math.pi / 2
            tip_x = turn_x + h * math.cos(turn_rad)
            tip_y = turn_y + h * math.sin(turn_rad)
            b1x = turn_x + h * 0.3 * math.cos(perp)
            b1y = turn_y + h * 0.3 * math.sin(perp)
            b2x = turn_x - h * 0.3 * math.cos(perp)
            b2y = turn_y - h * 0.3 * math.sin(perp)
            svg.add_polyline(
                [(tip_x, tip_y), (b1x, b1y), (b2x, b2y)],
                style=arrow_fill, closed=True,
            )

        main_lanes = self._lane_count(cfg.main_road_width_m)

        # --- N-S road arrows ---
        # LHT: northbound traffic uses WEST carriageway
        lht = cfg.traffic_side == "left"
        nb_dir = 90   # pointing north
        sb_dir = 270  # pointing south
        if not lht:
            nb_dir, sb_dir = sb_dir, nb_dir

        for i in range(main_lanes):
            # West carriageway lane centres
            lc_w = -half_main + (i + 0.5) * lw
            if lc_w >= -half_med:
                break
            # North approach
            _through(lc_w, half_cross + arrow_dist, sb_dir if lht else nb_dir)
            # South approach
            _through(lc_w, -half_cross - arrow_dist, nb_dir if lht else sb_dir)

        for i in range(main_lanes):
            # East carriageway lane centres
            lc_e = half_med + (i + 0.5) * lw
            if lc_e >= half_main:
                break
            _through(lc_e, half_cross + arrow_dist, nb_dir if lht else sb_dir)
            _through(lc_e, -half_cross - arrow_dist, sb_dir if lht else nb_dir)

        # Inner lanes: left-turn arrows near median
        inner_w = -half_med - lw * 0.5
        inner_e = half_med + lw * 0.5
        if lht:
            _left_turn(inner_w, half_cross + arrow_dist + 10, sb_dir)
            _left_turn(inner_e, -half_cross - arrow_dist - 10, nb_dir)
        else:
            _left_turn(inner_e, half_cross + arrow_dist + 10, sb_dir)
            _left_turn(inner_w, -half_cross - arrow_dist - 10, nb_dir)

        # Outer lanes: right-turn arrows
        outer_w = -half_main + lw * 0.5
        outer_e = half_main - lw * 0.5
        if lht:
            _right_turn(outer_w, half_cross + arrow_dist + 10, sb_dir)
            _right_turn(outer_e, -half_cross - arrow_dist - 10, nb_dir)
        else:
            _right_turn(outer_e, half_cross + arrow_dist + 10, sb_dir)
            _right_turn(outer_w, -half_cross - arrow_dist - 10, nb_dir)

        # --- E-W road arrows ---
        cross_lanes = self._lane_count(cfg.cross_road_width_m)
        eb_dir = 0    # pointing east
        wb_dir = 180  # pointing west

        for i in range(cross_lanes):
            # South carriageway
            lc_s = -half_cross + (i + 0.5) * lw
            if lc_s >= -half_med:
                break
            _through(half_main + arrow_dist, lc_s, wb_dir if lht else eb_dir)
            _through(-half_main - arrow_dist, lc_s, eb_dir if lht else wb_dir)

        for i in range(cross_lanes):
            # North carriageway
            lc_n = half_med + (i + 0.5) * lw
            if lc_n >= half_cross:
                break
            _through(half_main + arrow_dist, lc_n, eb_dir if lht else wb_dir)
            _through(-half_main - arrow_dist, lc_n, wb_dir if lht else eb_dir)

        svg.end_group()

    def _draw_crosswalks(self) -> None:
        """Draw zebra-stripe crosswalks on all four arms."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("crosswalks")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        stripe_w = 1.0
        stripe_gap = 1.2
        cw_depth = 3.0  # crosswalk depth (perpendicular to road)
        offset = 2.5  # gap from intersection edge
        cw_style = Style(stroke="none", stroke_width=0, fill="#FFFFFF", opacity=0.85)

        # North & South crosswalks (across N-S road)
        num_ns = int(cfg.main_road_width_m / (stripe_w + stripe_gap))
        for y_sign in [1, -1]:
            y_base = y_sign * (half_cross + offset)
            if y_sign < 0:
                y_base -= cw_depth
            for i in range(num_ns):
                sx = -half_main + i * (stripe_w + stripe_gap)
                svg.add_rect(sx, y_base, stripe_w, cw_depth, style=cw_style)

        # East & West crosswalks (across E-W road)
        num_ew = int(cfg.cross_road_width_m / (stripe_w + stripe_gap))
        for x_sign in [1, -1]:
            x_base = x_sign * (half_main + offset)
            if x_sign < 0:
                x_base -= cw_depth
            for i in range(num_ew):
                sy = -half_cross + i * (stripe_w + stripe_gap)
                svg.add_rect(x_base, sy, cw_depth, stripe_w, style=cw_style)

        svg.end_group()

    def _draw_signals(self) -> None:
        """Draw traffic signal posts at the four corners."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_main = cfg.main_road_width_m / 2 + 4
        half_cross = cfg.cross_road_width_m / 2 + 4

        corners = [
            (half_main, half_cross),
            (half_main, -half_cross),
            (-half_main, half_cross),
            (-half_main, -half_cross),
        ]
        for x, y in corners:
            svg.add_circle(
                x, y, 2.5,
                style=Style(fill="#333333", stroke="#222222", stroke_width=1),
            )
            for idx, clr in enumerate(
                [RoadStyles.SIGNAL_RED, RoadStyles.SIGNAL_YELLOW, RoadStyles.SIGNAL_GREEN]
            ):
                svg.add_circle(x, y + (idx - 1) * 2.2, 0.9, style=clr)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations around the junction."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_main = cfg.main_road_width_m / 2
        half_cross = cfg.cross_road_width_m / 2
        app = cfg.approach_length_m

        # Main road width (top)
        svg.add_dimension(
            -half_main, app - 10,
            half_main, app - 10,
            f"Main: {cfg.main_road_width_m:.0f}m", offset=8,
        )
        # Cross road width (right)
        svg.add_dimension(
            app - 10, -half_cross,
            app - 10, half_cross,
            f"Cross: {cfg.cross_road_width_m:.0f}m", offset=8,
        )
        # Junction footprint (bottom)
        svg.add_dimension(
            -half_main, -app + 8,
            half_main, -app + 8,
            f"Footprint: {cfg.main_road_width_m:.0f} \u00d7 {cfg.cross_road_width_m:.0f}m",
            offset=-8,
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, compass, scale bar, and cardinal labels."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        app = cfg.approach_length_m
        side_label = "LHT" if cfg.traffic_side == "left" else "RHT"

        svg.add_text(
            0, app - 18,
            "STANDARD CROSS JUNCTION (4-ARM SIGNALISED)",
            Style(stroke="#333333", font_size=13),
        )
        svg.add_text(
            0, app - 28,
            f"32 conflict points | 4 signal phases | Traffic: {side_label}",
            Style(stroke="#666666", font_size=9),
        )

        svg.add_compass(app - 25, app - 25, size=16)
        svg.add_scale_bar(-app + 10, -app + 10, length_m=20)

        # Cardinal direction labels at road ends
        svg.add_text(0, app - 5, "N", Style(stroke="#0066CC", font_size=10))
        svg.add_text(0, -app + 3, "S", Style(stroke="#0066CC", font_size=10))
        svg.add_text(app - 3, 0, "E", Style(stroke="#0066CC", font_size=10))
        svg.add_text(-app + 3, 0, "W", Style(stroke="#0066CC", font_size=10))

        svg.end_group()
