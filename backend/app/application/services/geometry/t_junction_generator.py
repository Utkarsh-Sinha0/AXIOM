"""
AXIOM Urban V4.0 - T-Junction Generator

Generates parametric SVG visualizations for 3-arm T-junction designs
with channelisation.

Key features:
- Main road (E-W) with side road joining from the south (T shape)
- Channelisation island at the junction mouth directing turning traffic
- Turning radii (curb curves) at both junction corners
- Lane markings, stop lines, crosswalks, signal posts
- 9 conflict points with 3-phase signal operation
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
class TJunctionConfig:
    """Configuration for T-Junction generation."""

    main_road_width_m: float = 20.0
    side_road_width_m: float = 12.0
    approach_length_m: float = 120.0
    lane_width_m: float = 3.5
    median_width_m: float = 4.0
    channel_radius_m: float = 8.0
    include_signals: bool = True
    include_channelization: bool = True
    include_dimensions: bool = True
    scale: float = 2.5
    canvas_width: int = 900
    canvas_height: int = 800
    traffic_side: str = "left"


@dataclass
class TJunctionResult:
    """Result from T-Junction generation."""

    success: bool
    svg: str
    config: TJunctionConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class TJunctionGenerator:
    """Generator for 3-arm T-junction layouts with channelisation."""

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: TJunctionConfig | None = None

    # -- public API ---------------------------------------------------------

    def generate(
        self,
        main_road_width_m: float = 20.0,
        side_road_width_m: float = 12.0,
        include_dimensions: bool = True,
        record_primitives: bool = True,
        **kwargs: Any,
    ) -> TJunctionResult:
        try:
            self.config = TJunctionConfig(
                main_road_width_m=main_road_width_m,
                side_road_width_m=side_road_width_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(TJunctionConfig, k)},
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
            self._draw_intersection_area()
            self._draw_medians()
            self._draw_lane_markings()
            self._draw_stop_lines()
            self._draw_turning_radii()
            self._draw_crosswalks()
            self._draw_lane_arrows()

            if cfg.include_channelization:
                self._draw_channelization_island()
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

            return TJunctionResult(
                success=True,
                svg=svg_output,
                config=cfg,
                metadata={
                    "type": "T-Junction",
                    "conflict_points": 9,
                    "signal_phases": 3,
                    "main_road_width_m": cfg.main_road_width_m,
                    "side_road_width_m": cfg.side_road_width_m,
                    "channel_radius_m": cfg.channel_radius_m,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return TJunctionResult(
                success=False,
                svg="",
                config=self.config or TJunctionConfig(),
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

    @staticmethod
    def _quarter_arc_points(
        cx: float,
        cy: float,
        r: float,
        start_deg: float,
        end_deg: float,
        segments: int = 16,
    ) -> list[tuple[float, float]]:
        """Generate points along a circular arc (for polyline-based curves)."""
        pts: list[tuple[float, float]] = []
        for i in range(segments + 1):
            t = start_deg + (end_deg - start_deg) * i / segments
            rad = math.radians(t)
            pts.append((cx + r * math.cos(rad), cy + r * math.sin(rad)))
        return pts

    # -- drawing helpers ----------------------------------------------------

    def _draw_road_surfaces(self) -> None:
        """Draw pavement and edge lines for main road and side road."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("road_surfaces")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        app = cfg.approach_length_m

        # Main road (E-W) — full width
        svg.add_rect(
            -app, -half_main,
            app * 2, cfg.main_road_width_m,
            style=RoadStyles.PAVEMENT,
        )

        # Side road (S) — from south edge of main road downward
        svg.add_rect(
            -half_side, -half_main - app,
            cfg.side_road_width_m, app,
            style=RoadStyles.PAVEMENT,
        )

        # Edge lines — main road
        svg.add_line(-app, half_main, app, half_main, style=RoadStyles.EDGE_LINE)
        # South edge of main road — break where side road meets
        svg.add_line(-app, -half_main, -half_side, -half_main, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_side, -half_main, app, -half_main, style=RoadStyles.EDGE_LINE)

        # Edge lines — side road
        svg.add_line(-half_side, -half_main, -half_side, -half_main - app, style=RoadStyles.EDGE_LINE)
        svg.add_line(half_side, -half_main, half_side, -half_main - app, style=RoadStyles.EDGE_LINE)

        svg.end_group()

    def _draw_intersection_area(self) -> None:
        """Darker pavement at the junction merge area."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("intersection_area")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2

        # Junction box where side road meets main road
        svg.add_rect(
            -half_side, -half_main,
            cfg.side_road_width_m, cfg.main_road_width_m,
            style=Style(fill="#555555", stroke="none"),
        )

        svg.end_group()

    def _draw_medians(self) -> None:
        """Draw centre medians on main road approaches (east and west of junction)."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("medians")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        half_med = cfg.median_width_m / 2
        app = cfg.approach_length_m
        gap = 2.0

        # East median (right of junction)
        svg.add_rect(
            half_side + gap, -half_med,
            app - half_side - gap, cfg.median_width_m,
            style=RoadStyles.MEDIAN,
        )
        # West median (left of junction)
        svg.add_rect(
            -app, -half_med,
            app - half_side - gap, cfg.median_width_m,
            style=RoadStyles.MEDIAN,
        )

        # Side road median (if wide enough for 2+ lanes per carriageway)
        side_cw = self._carriageway_width(cfg.side_road_width_m)
        if side_cw >= cfg.lane_width_m * 1.5:
            svg.add_rect(
                -half_med, -half_main - app,
                cfg.median_width_m, app - gap,
                style=RoadStyles.MEDIAN,
            )
            svg.add_line(
                0, -half_main - gap,
                0, -half_main - app,
                style=RoadStyles.CENTER_LINE,
            )

        # Yellow centre lines on main road arms
        svg.add_line(half_side + gap, 0, app, 0, style=RoadStyles.CENTER_LINE)
        svg.add_line(-half_side - gap, 0, -app, 0, style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw dashed lane lines within each carriageway."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_markings")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        half_med = cfg.median_width_m / 2
        app = cfg.approach_length_m
        lw = cfg.lane_width_m
        gap = 3.0

        main_lanes = self._lane_count(cfg.main_road_width_m)
        side_lanes = self._lane_count(cfg.side_road_width_m)

        # Main road — south carriageway lanes (y from -half_main to -half_med)
        for i in range(1, main_lanes):
            y = -half_main + i * lw
            if y < -half_med:
                svg.add_line(half_side + gap, y, app, y, style=RoadStyles.LANE_LINE)
                svg.add_line(-half_side - gap, y, -app, y, style=RoadStyles.LANE_LINE)

        # Main road — north carriageway lanes (y from half_med to half_main)
        for i in range(1, main_lanes):
            y = half_med + i * lw
            if y < half_main:
                svg.add_line(half_side + gap, y, app, y, style=RoadStyles.LANE_LINE)
                svg.add_line(-half_side - gap, y, -app, y, style=RoadStyles.LANE_LINE)

        # Side road — west carriageway (x from -half_side to -half_med)
        for i in range(1, side_lanes):
            x = -half_side + i * lw
            if x < -half_med:
                svg.add_line(
                    x, -half_main - gap,
                    x, -half_main - app,
                    style=RoadStyles.LANE_LINE,
                )

        # Side road — east carriageway (x from half_med to half_side)
        for i in range(1, side_lanes):
            x = half_med + i * lw
            if x < half_side:
                svg.add_line(
                    x, -half_main - gap,
                    x, -half_main - app,
                    style=RoadStyles.LANE_LINE,
                )

        svg.end_group()

    def _draw_stop_lines(self) -> None:
        """Draw stop lines on each approach arm."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("stop_lines")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        half_med = cfg.median_width_m / 2

        # Side road stop line (at junction mouth)
        svg.add_line(
            -half_side, -half_main - 1,
            -half_med, -half_main - 1,
            style=RoadStyles.STOP_LINE,
        )
        svg.add_line(
            half_med, -half_main - 1,
            half_side, -half_main - 1,
            style=RoadStyles.STOP_LINE,
        )

        # East approach stop line
        svg.add_line(
            half_side + 1, -half_main,
            half_side + 1, -half_med,
            style=RoadStyles.STOP_LINE,
        )
        svg.add_line(
            half_side + 1, half_med,
            half_side + 1, half_main,
            style=RoadStyles.STOP_LINE,
        )

        # West approach stop line
        svg.add_line(
            -half_side - 1, -half_main,
            -half_side - 1, -half_med,
            style=RoadStyles.STOP_LINE,
        )
        svg.add_line(
            -half_side - 1, half_med,
            -half_side - 1, half_main,
            style=RoadStyles.STOP_LINE,
        )

        svg.end_group()

    def _draw_turning_radii(self) -> None:
        """Draw curb-radius curves at junction corners using polylines."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("turning_radii")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        r = cfg.channel_radius_m
        curb_style = Style(stroke="#AAAAAA", stroke_width=2, fill="none")

        # SW corner: side road west edge meets main road south edge
        # Arc centre inside the road at (-half_side + r, -half_main + r)
        # Arc from 180° (left) sweeping CCW to 270° (down)
        sw_pts = self._quarter_arc_points(
            -half_side + r, -half_main + r,
            r, 180, 270, segments=16,
        )
        svg.add_polyline(sw_pts, style=curb_style)

        # SE corner: side road east edge meets main road south edge
        # Arc centre at (half_side - r, -half_main + r)
        # Arc from 270° sweeping CCW to 360° (right)
        se_pts = self._quarter_arc_points(
            half_side - r, -half_main + r,
            r, 270, 360, segments=16,
        )
        svg.add_polyline(se_pts, style=curb_style)

        # Draw the larger outer turning guide curves (for vehicle swept path)
        outer_r = r + cfg.lane_width_m
        outer_style = Style(
            stroke="#BBBBBB", stroke_width=1.0,
            fill="none", stroke_dasharray="6,4",
        )
        sw_outer = self._quarter_arc_points(
            -half_side + r, -half_main + r,
            outer_r, 180, 270, segments=16,
        )
        svg.add_polyline(sw_outer, style=outer_style)

        se_outer = self._quarter_arc_points(
            half_side - r, -half_main + r,
            outer_r, 270, 360, segments=16,
        )
        svg.add_polyline(se_outer, style=outer_style)

        svg.end_group()

    def _draw_channelization_island(self) -> None:
        """Draw a teardrop-shaped channelisation island at the junction mouth."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("channelization_island")

        half_main = cfg.main_road_width_m / 2
        half_med = cfg.median_width_m / 2
        island_length = min(cfg.side_road_width_m * 0.7, 10.0)
        island_half_w = half_med * 0.8

        # Pointed end faces north (into junction), wide end faces south
        nose_y = -half_main - 1.5
        tail_y = -half_main - 1.5 - island_length
        mid_y = (nose_y + tail_y) / 2

        island_pts: list[tuple[float, float]] = [
            (0, nose_y),  # pointed nose
            (island_half_w * 0.5, mid_y + island_length * 0.15),
            (island_half_w, mid_y),
            (island_half_w, tail_y + 2),
            (island_half_w * 0.6, tail_y),
            (-island_half_w * 0.6, tail_y),
            (-island_half_w, tail_y + 2),
            (-island_half_w, mid_y),
            (-island_half_w * 0.5, mid_y + island_length * 0.15),
        ]
        svg.add_polyline(island_pts, style=RoadStyles.ISLAND, closed=True)

        # Label
        svg.add_text(
            0, mid_y - 1,
            "ISLAND",
            Style(stroke="#336633", font_size=6),
        )

        svg.end_group()

    def _draw_crosswalks(self) -> None:
        """Draw zebra crosswalks at the junction."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("crosswalks")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        stripe_w = 1.0
        stripe_gap = 1.2
        cw_depth = 3.0
        offset = 2.5
        cw_style = Style(stroke="none", stroke_width=0, fill="#FFFFFF", opacity=0.85)

        # Crosswalk on east side of junction (across main road, north of side road)
        x_base = half_side + offset
        num_ns = int(cfg.main_road_width_m / (stripe_w + stripe_gap))
        for i in range(num_ns):
            sy = -half_main + i * (stripe_w + stripe_gap)
            svg.add_rect(x_base, sy, cw_depth, stripe_w, style=cw_style)

        # Crosswalk on west side of junction
        x_base_w = -half_side - offset - cw_depth
        for i in range(num_ns):
            sy = -half_main + i * (stripe_w + stripe_gap)
            svg.add_rect(x_base_w, sy, cw_depth, stripe_w, style=cw_style)

        # Crosswalk across the side road (at junction mouth)
        y_base = -half_main - offset - cw_depth
        num_ew = int(cfg.side_road_width_m / (stripe_w + stripe_gap))
        for i in range(num_ew):
            sx = -half_side + i * (stripe_w + stripe_gap)
            svg.add_rect(sx, y_base, stripe_w, cw_depth, style=cw_style)

        svg.end_group()

    def _draw_lane_arrows(self) -> None:
        """Draw directional arrows on approach lanes."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("lane_arrows")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        half_med = cfg.median_width_m / 2
        lw = cfg.lane_width_m
        a_len = 4.0
        arrow_dist = 18.0
        arrow_fill = RoadStyles.ARROW
        stem_style = Style(stroke="#FFFFFF", stroke_width=1.5, fill="none")

        def _through(cx: float, cy: float, direction_deg: float) -> None:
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
            rad = math.radians(direction_deg)
            sx = cx + a_len * math.cos(rad)
            sy = cy + a_len * math.sin(rad)
            svg.add_line(cx, cy, sx, sy, style=stem_style)
            t_rad = math.radians(direction_deg + 90)
            tx = sx + a_len * 0.7 * math.cos(t_rad)
            ty = sy + a_len * 0.7 * math.sin(t_rad)
            svg.add_line(sx, sy, tx, ty, style=stem_style)
            h = a_len * 0.4
            perp = t_rad + math.pi / 2
            svg.add_polyline(
                [
                    (tx + h * math.cos(t_rad), ty + h * math.sin(t_rad)),
                    (tx + h * 0.3 * math.cos(perp), ty + h * 0.3 * math.sin(perp)),
                    (tx - h * 0.3 * math.cos(perp), ty - h * 0.3 * math.sin(perp)),
                ],
                style=arrow_fill, closed=True,
            )

        def _right_turn(cx: float, cy: float, direction_deg: float) -> None:
            rad = math.radians(direction_deg)
            sx = cx + a_len * math.cos(rad)
            sy = cy + a_len * math.sin(rad)
            svg.add_line(cx, cy, sx, sy, style=stem_style)
            t_rad = math.radians(direction_deg - 90)
            tx = sx + a_len * 0.7 * math.cos(t_rad)
            ty = sy + a_len * 0.7 * math.sin(t_rad)
            svg.add_line(sx, sy, tx, ty, style=stem_style)
            h = a_len * 0.4
            perp = t_rad + math.pi / 2
            svg.add_polyline(
                [
                    (tx + h * math.cos(t_rad), ty + h * math.sin(t_rad)),
                    (tx + h * 0.3 * math.cos(perp), ty + h * 0.3 * math.sin(perp)),
                    (tx - h * 0.3 * math.cos(perp), ty - h * 0.3 * math.sin(perp)),
                ],
                style=arrow_fill, closed=True,
            )

        lht = cfg.traffic_side == "left"
        main_lanes = self._lane_count(cfg.main_road_width_m)
        side_lanes = self._lane_count(cfg.side_road_width_m)

        eb_dir = 0
        wb_dir = 180

        # Main road — through arrows on each carriageway
        for i in range(main_lanes):
            # South carriageway (y from -half_main to -half_med)
            lc_s = -half_main + (i + 0.5) * lw
            if lc_s >= -half_med:
                break
            # East approach
            _through(half_side + arrow_dist, lc_s, wb_dir if lht else eb_dir)
            # West approach
            _through(-half_side - arrow_dist, lc_s, eb_dir if lht else wb_dir)

        for i in range(main_lanes):
            # North carriageway (y from half_med to half_main)
            lc_n = half_med + (i + 0.5) * lw
            if lc_n >= half_main:
                break
            _through(half_side + arrow_dist, lc_n, eb_dir if lht else wb_dir)
            _through(-half_side - arrow_dist, lc_n, wb_dir if lht else eb_dir)

        # Main road — left/right turn arrows at the junction
        inner_s = -half_main + lw * 0.5  # inner lane of south carriageway
        if lht:
            # EB inner lane turns left into side road
            _left_turn(-half_side - arrow_dist - 8, inner_s, eb_dir)
            # WB inner lane turns left is not possible (no north arm)
            # Right turn from east approach into side road
            outer_s_e = -half_main + lw * 0.5
            _right_turn(half_side + arrow_dist + 8, outer_s_e, wb_dir)
        else:
            _right_turn(-half_side - arrow_dist - 8, inner_s, eb_dir)
            _left_turn(half_side + arrow_dist + 8, inner_s, wb_dir)

        # Side road arrows — through direction is north (into junction)
        for i in range(side_lanes):
            lc_w = -half_side + (i + 0.5) * lw
            if lc_w >= -half_med:
                break
            _through(lc_w, -half_main - arrow_dist, 90 if lht else 90)

        for i in range(side_lanes):
            lc_e = half_med + (i + 0.5) * lw
            if lc_e >= half_side:
                break
            _through(lc_e, -half_main - arrow_dist, 90)

        # Side road inner lane — left / right turn arrows
        inner_side = -half_side + lw * 0.5
        outer_side = half_side - lw * 0.5
        if lht:
            _left_turn(inner_side, -half_main - arrow_dist - 8, 90)
            _right_turn(outer_side, -half_main - arrow_dist - 8, 90)
        else:
            _right_turn(inner_side, -half_main - arrow_dist - 8, 90)
            _left_turn(outer_side, -half_main - arrow_dist - 8, 90)

        svg.end_group()

    def _draw_signals(self) -> None:
        """Draw traffic signal posts at three corners of the junction."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("signals")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        offset = 4.0

        # Three signal posts: NE corner, NW corner, and south (side road)
        positions = [
            (half_side + offset, half_main + offset),    # NE
            (-half_side - offset, half_main + offset),   # NW
            (0, -half_main - offset),                    # South (side road)
        ]
        for x, y in positions:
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
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("dimensions")

        half_main = cfg.main_road_width_m / 2
        half_side = cfg.side_road_width_m / 2
        app = cfg.approach_length_m

        # Main road width
        svg.add_dimension(
            app - 12, -half_main,
            app - 12, half_main,
            f"Main: {cfg.main_road_width_m:.0f}m", offset=8,
        )

        # Side road width
        svg.add_dimension(
            -half_side, -half_main - app + 8,
            half_side, -half_main - app + 8,
            f"Side: {cfg.side_road_width_m:.0f}m", offset=-8,
        )

        # Channel radius
        if cfg.include_channelization:
            svg.add_text(
                -half_side - 8, -half_main - 4,
                f"R={cfg.channel_radius_m:.0f}m",
                Style(stroke="#0066CC", font_size=8),
            )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, compass, scale bar, and approach labels."""
        cfg = self.config
        svg = self.svg
        svg.begin_group("annotations")

        half_main = cfg.main_road_width_m / 2
        app = cfg.approach_length_m
        side_label = "LHT" if cfg.traffic_side == "left" else "RHT"

        svg.add_text(
            0, half_main + app - 18,
            "T-JUNCTION (3-ARM WITH CHANNELISATION)",
            Style(stroke="#333333", font_size=13),
        )
        svg.add_text(
            0, half_main + app - 28,
            f"9 conflict points | 3 signal phases | Traffic: {side_label}",
            Style(stroke="#666666", font_size=9),
        )

        svg.add_compass(app - 25, half_main + app - 25, size=16)
        svg.add_scale_bar(-app + 10, -half_main - app + 10, length_m=20)

        # Approach labels
        svg.add_text(app - 3, 0, "E", Style(stroke="#0066CC", font_size=10))
        svg.add_text(-app + 3, 0, "W", Style(stroke="#0066CC", font_size=10))
        svg.add_text(0, -half_main - app + 5, "S", Style(stroke="#0066CC", font_size=10))
        svg.add_text(0, half_main + 5, "N (no arm)", Style(stroke="#999999", font_size=8))

        svg.end_group()
