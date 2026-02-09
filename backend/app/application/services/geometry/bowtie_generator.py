"""
AXIOM Urban V2.0 - Bowtie Intersection Generator

Generates SVG visualizations for dual-roundabout Bowtie intersection designs.
A bowtie intersection consists of two mini or standard roundabouts placed close
together and connected by a short link road, forming a shape reminiscent of a
bow tie.  It is used where a conventional four-leg intersection needs grade
separation of conflicting movements without a full grade-separated interchange.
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
class BowtieConfig:
    """Configuration for Bowtie intersection generation."""

    # Roundabout geometry
    roundabout_radius_m: float = 18.0     # Inscribed circle radius
    circulating_width_m: float = 7.0      # Width of circulating roadway
    connector_length_m: float = 40.0      # Centre-to-centre distance minus 2×outer_r
    approach_length_m: float = 80.0       # Length of approach arms
    approach_width_m: float = 8.0         # Width of each approach road

    # Visual settings
    include_dimensions: bool = True
    scale: float = 2.2
    canvas_width: int = 1100
    canvas_height: int = 700

    # Driving side
    traffic_side: str = "left"  # "left" (clockwise) or "right" (counter-clockwise)


@dataclass
class BowtieResult:
    """Result from Bowtie intersection generation."""

    success: bool
    svg: str
    config: BowtieConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class BowtieGenerator:
    """
    Generator for dual-roundabout Bowtie intersection layouts.

    A Bowtie intersection places two roundabouts close together on the
    main road, joined by a short connector.  Cross-road traffic uses the
    roundabouts to make all turning movements.  Approach roads attach at
    the outer sides of each roundabout.

    Key features:
    - Two compact roundabouts linked along the main corridor
    - Splitter islands on each approach
    - Reduced conflict points vs. a conventional signal
    - Natural speed management through deflection

    Usage:
        gen = BowtieGenerator()
        result = gen.generate()
        svg_string = result.svg
    """

    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: BowtieConfig | None = None

    def generate(
        self,
        roundabout_radius_m: float = 18.0,
        circulating_width_m: float = 7.0,
        connector_length_m: float = 40.0,
        approach_length_m: float = 80.0,
        approach_width_m: float = 8.0,
        include_dimensions: bool = True,
        traffic_side: str = "left",
        record_primitives: bool = False,
        **kwargs,
    ) -> BowtieResult:
        """Generate a Bowtie intersection layout SVG."""
        try:
            self.config = BowtieConfig(
                roundabout_radius_m=roundabout_radius_m,
                circulating_width_m=circulating_width_m,
                connector_length_m=connector_length_m,
                approach_length_m=approach_length_m,
                approach_width_m=approach_width_m,
                include_dimensions=include_dimensions,
                traffic_side=(traffic_side if traffic_side in {"left", "right"} else "left"),
                **{k: v for k, v in kwargs.items() if hasattr(BowtieConfig, k)},
            )

            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#D4E4D4",
                scale=self.config.scale,
                record_primitives=record_primitives,
            )

            self._draw_connector()
            self._draw_roundabouts()
            self._draw_approaches()
            self._draw_splitter_islands()
            self._draw_lane_markings()
            self._draw_circulation_arrows()

            if self.config.include_dimensions:
                self._draw_dimensions()

            self._draw_annotations()

            svg_output = self.svg.render()
            primitives = (
                list(getattr(self.svg, "primitives", []) or [])
                if record_primitives
                else []
            )

            return BowtieResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "Bowtie Intersection",
                    "roundabout_count": 2,
                    "conflict_points": 16,
                    "traffic_side": self.config.traffic_side,
                    "outer_radius_m": roundabout_radius_m + circulating_width_m,
                    "primitives": primitives,
                },
            )

        except Exception as exc:
            return BowtieResult(
                success=False,
                svg="",
                config=self.config or BowtieConfig(),
                error=str(exc),
            )

    # ------------------------------------------------------------------
    # Geometry helpers
    # ------------------------------------------------------------------

    def _roundabout_centres(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """Return (cx, cy) for the west and east roundabouts."""
        cfg = self.config
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m
        half_span = outer_r + cfg.connector_length_m / 2.0
        return (-half_span, 0.0), (half_span, 0.0)

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_connector(self) -> None:
        """Draw the short link road connecting the two roundabouts."""
        cfg = self.config
        svg = self.svg
        (lx, ly), (rx, ry) = self._roundabout_centres()
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m
        half_w = cfg.approach_width_m / 2.0

        svg.begin_group("connector")

        # Road surface between the two roundabouts
        svg.add_rect(
            lx + outer_r,
            -half_w,
            (rx - lx) - 2 * outer_r,
            cfg.approach_width_m,
            style=RoadStyles.PAVEMENT,
        )

        # Edge lines
        svg.add_line(lx + outer_r, half_w, rx - outer_r, half_w, style=RoadStyles.EDGE_LINE)
        svg.add_line(lx + outer_r, -half_w, rx - outer_r, -half_w, style=RoadStyles.EDGE_LINE)

        # Center line
        svg.add_line(lx + outer_r, 0, rx - outer_r, 0, style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_roundabouts(self) -> None:
        """Draw both roundabout circles (outer pavement + inner island)."""
        cfg = self.config
        svg = self.svg
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m

        svg.begin_group("roundabouts")

        for cx, cy in self._roundabout_centres():
            # Outer circulatory area
            svg.add_circle(cx, cy, outer_r, style=RoadStyles.PAVEMENT)

            # Inner island
            svg.add_circle(
                cx, cy, cfg.roundabout_radius_m,
                style=Style(fill="#448844", stroke="#336633", stroke_width=2),
            )

            # Decorative inner
            svg.add_circle(
                cx, cy, cfg.roundabout_radius_m - 3,
                style=Style(fill="#66AA66", stroke="none"),
            )

            # Centre dot
            svg.add_circle(cx, cy, 1.5, style=Style(fill="#333333", stroke="none"))

        svg.end_group()

    def _draw_approaches(self) -> None:
        """Draw approach arms on each roundabout (excluding the connector direction)."""
        cfg = self.config
        svg = self.svg
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m
        half_w = cfg.approach_width_m / 2.0

        svg.begin_group("approaches")

        (lx, ly), (rx, ry) = self._roundabout_centres()

        # West roundabout approaches: W, NW, SW  (angles 180, 135, 225)
        west_angles = [180.0, 120.0, 240.0]
        # East roundabout approaches: E, NE, SE  (angles 0, 45, 315)
        east_angles = [0.0, 60.0, 300.0]

        for cx, cy, angles in [(lx, ly, west_angles), (rx, ry, east_angles)]:
            for angle in angles:
                a = math.radians(angle)
                # Start just outside the outer circle
                x0 = cx + (outer_r + 2) * math.cos(a)
                y0 = cy + (outer_r + 2) * math.sin(a)
                x1 = cx + (outer_r + cfg.approach_length_m) * math.cos(a)
                y1 = cy + (outer_r + cfg.approach_length_m) * math.sin(a)

                # Perpendicular offset
                p = a + math.pi / 2.0
                dx = half_w * math.cos(p)
                dy = half_w * math.sin(p)

                pts = [
                    (x0 + dx, y0 + dy),
                    (x1 + dx, y1 + dy),
                    (x1 - dx, y1 - dy),
                    (x0 - dx, y0 - dy),
                ]
                svg.add_polyline(pts, style=RoadStyles.PAVEMENT, closed=True)

                # Edge lines
                svg.add_line(x0 + dx, y0 + dy, x1 + dx, y1 + dy, style=RoadStyles.EDGE_LINE)
                svg.add_line(x0 - dx, y0 - dy, x1 - dx, y1 - dy, style=RoadStyles.EDGE_LINE)

                # Center line
                svg.add_line(x0, y0, x1, y1, style=RoadStyles.CENTER_LINE)

        svg.end_group()

    def _draw_splitter_islands(self) -> None:
        """Draw teardrop splitter islands on each approach arm."""
        cfg = self.config
        svg = self.svg
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m
        island_len = 12.0
        island_half_w = 1.8

        svg.begin_group("splitters")

        (lx, ly), (rx, ry) = self._roundabout_centres()
        west_angles = [180.0, 120.0, 240.0]
        east_angles = [0.0, 60.0, 300.0]

        for cx, cy, angles in [(lx, ly, west_angles), (rx, ry, east_angles)]:
            for angle in angles:
                a = math.radians(angle)
                start_r = outer_r + 4
                end_r = start_r + island_len

                x0 = cx + start_r * math.cos(a)
                y0 = cy + start_r * math.sin(a)
                x1 = cx + end_r * math.cos(a)
                y1 = cy + end_r * math.sin(a)

                p = a + math.pi / 2.0
                dx = island_half_w * math.cos(p)
                dy = island_half_w * math.sin(p)

                pts = [
                    (x0, y0),  # pointed nose
                    (x1 + dx, y1 + dy),
                    (x1 - dx, y1 - dy),
                ]
                svg.add_polyline(pts, style=RoadStyles.ISLAND, closed=True)

        svg.end_group()

    def _draw_lane_markings(self) -> None:
        """Draw yield lines at each roundabout entry."""
        cfg = self.config
        svg = self.svg
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m

        svg.begin_group("yield_lines")

        (lx, ly), (rx, ry) = self._roundabout_centres()
        west_angles = [180.0, 120.0, 240.0, 0.0]  # include connector entries
        east_angles = [0.0, 60.0, 300.0, 180.0]

        yield_style = Style(stroke="#FFFFFF", stroke_width=2.5, stroke_dasharray="5,5", fill="none")

        for cx, cy, angles in [(lx, ly, west_angles), (rx, ry, east_angles)]:
            for angle in angles:
                a = math.radians(angle)
                p = a + math.pi / 2.0

                x = cx + (outer_r + 2) * math.cos(a)
                y = cy + (outer_r + 2) * math.sin(a)
                hw = cfg.approach_width_m / 2.0

                x1 = x + hw * math.cos(p)
                y1 = y + hw * math.sin(p)
                x2 = x - hw * math.cos(p)
                y2 = y - hw * math.sin(p)

                svg.add_line(x1, y1, x2, y2, style=yield_style)

        svg.end_group()

    def _draw_circulation_arrows(self) -> None:
        """Draw directional arrows inside the circulating lanes."""
        cfg = self.config
        svg = self.svg

        svg.begin_group("arrows")

        r = cfg.roundabout_radius_m + cfg.circulating_width_m * 0.55
        arrow_style = Style(stroke="#FFFFFF", stroke_width=1.5)

        for cx, cy in self._roundabout_centres():
            for i in range(6):
                ang = i * 60.0 + 15.0
                a = math.radians(ang)
                x = cx + r * math.cos(a)
                y = cy + r * math.sin(a)

                dir_ang = ang - 90.0 if cfg.traffic_side == "left" else ang + 90.0
                d = math.radians(dir_ang)
                ax = x + 3.5 * math.cos(d)
                ay = y + 3.5 * math.sin(d)

                svg.add_arrow(x, y, ax, ay, head_size=3.5, style=arrow_style)

        svg.end_group()

    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        svg = self.svg
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m

        svg.begin_group("dimensions")

        (lx, ly), (rx, ry) = self._roundabout_centres()

        # West roundabout radius
        svg.add_line(lx, ly, lx + cfg.roundabout_radius_m, ly, style=RoadStyles.DIMENSION)
        svg.add_text(
            lx + cfg.roundabout_radius_m / 2, ly + 3,
            f"R={cfg.roundabout_radius_m}m",
            Style(stroke="#0066CC", font_size=8),
        )

        # Outer radius
        svg.add_line(rx, ry, rx + outer_r, ry, style=RoadStyles.DIMENSION)
        svg.add_text(
            rx + outer_r / 2, ry - 4,
            f"R_out={outer_r}m",
            Style(stroke="#0066CC", font_size=8),
        )

        # Centre-to-centre distance
        c2c = rx - lx
        svg.add_dimension(
            lx, -outer_r - 25,
            rx, -outer_r - 25,
            f"C-C: {c2c:.0f}m",
            offset=8,
        )

        # Connector length
        conn_start_x = lx + outer_r
        conn_end_x = rx - outer_r
        svg.add_dimension(
            conn_start_x, outer_r + 15,
            conn_end_x, outer_r + 15,
            f"Connector: {cfg.connector_length_m}m",
            offset=8,
        )

        # Circulating width callout
        svg.add_text(
            lx - outer_r - 8, ly,
            f"Circ. {cfg.circulating_width_m}m",
            Style(stroke="#0066CC", font_size=7),
        )

        svg.end_group()

    def _draw_annotations(self) -> None:
        """Draw title, labels, compass and scale bar."""
        cfg = self.config
        svg = self.svg
        outer_r = cfg.roundabout_radius_m + cfg.circulating_width_m

        svg.begin_group("annotations")

        # Title
        svg.add_text(
            0,
            cfg.canvas_height / (2 * cfg.scale) - 15,
            "BOWTIE INTERSECTION",
            Style(stroke="#0f172a", font_size=14),
        )

        circ_label = "CLOCKWISE (LHT)" if cfg.traffic_side == "left" else "CCW (RHT)"
        svg.add_text(
            0,
            cfg.canvas_height / (2 * cfg.scale) - 30,
            circ_label,
            Style(stroke="#475569", font_size=10),
        )

        # Roundabout labels
        (lx, ly), (rx, ry) = self._roundabout_centres()
        svg.add_text(lx, ly, "W", Style(stroke="#FFFFFF", font_size=10))
        svg.add_text(rx, ry, "E", Style(stroke="#FFFFFF", font_size=10))

        # Compass
        svg.add_compass(
            cfg.canvas_width / (2 * cfg.scale) - 30,
            cfg.canvas_height / (2 * cfg.scale) - 50,
            size=18,
        )

        # Scale bar
        svg.add_scale_bar(
            -(cfg.canvas_width / (2 * cfg.scale)) + 20,
            -(cfg.canvas_height / (2 * cfg.scale)) + 20,
            length_m=20,
        )

        svg.end_group()
