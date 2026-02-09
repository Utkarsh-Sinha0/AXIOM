"""
AXIOM Urban - Roundabout Generator

Minimal parametric SVG generator for standard/mini roundabouts.
Driving-side aware:
- LHT -> clockwise circulation
- RHT -> counter-clockwise circulation
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from app.application.services.svg_generator import SVGGenerator, Style, RoadStyles


@dataclass
class RoundaboutConfig:
    entry_count: int = 4
    inner_radius_m: float = 18.0
    circulating_width_m: float = 8.0
    approach_length_m: float = 55.0
    approach_width_m: float = 8.0
    splitter_length_m: float = 18.0
    splitter_width_m: float = 3.2
    scale: float = 3.2
    canvas_width: int = 820
    canvas_height: int = 820
    traffic_side: str = "left"  # left (clockwise) or right (counter-clockwise)
    variant: str = "standard"   # standard or mini


@dataclass
class RoundaboutResult:
    success: bool
    svg: str
    config: RoundaboutConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class RoundaboutGenerator:
    def __init__(self) -> None:
        self.svg: SVGGenerator | None = None
        self.config: RoundaboutConfig | None = None

    def generate(
        self,
        entry_count: int = 4,
        traffic_side: str = "left",
        variant: str = "standard",
        inner_radius_m: float | None = None,
        record_primitives: bool = False,
        **kwargs,
    ) -> RoundaboutResult:
        try:
            if entry_count < 3 or entry_count > 6:
                return RoundaboutResult(
                    success=False,
                    svg="",
                    config=RoundaboutConfig(),
                    error=f"entry_count must be 3..6, got {entry_count}",
                )

            ts = traffic_side if traffic_side in {"left", "right"} else "left"
            v = variant if variant in {"standard", "mini"} else "standard"

            cfg = RoundaboutConfig(
                entry_count=entry_count,
                traffic_side=ts,
                variant=v,
                **{k: v for k, v in kwargs.items() if hasattr(RoundaboutConfig, k)},
            )
            if inner_radius_m is not None:
                cfg.inner_radius_m = float(inner_radius_m)
            if cfg.variant == "mini":
                cfg.inner_radius_m = min(cfg.inner_radius_m, 12.0)
                cfg.circulating_width_m = min(cfg.circulating_width_m, 7.0)

            self.config = cfg
            self.svg = SVGGenerator(
                width=cfg.canvas_width,
                height=cfg.canvas_height,
                background="#D4E4D4",
                scale=cfg.scale,
                record_primitives=record_primitives,
            )

            self._draw_roundabout()
            self._draw_approaches()
            self._draw_splitters()
            self._draw_arrows()
            self._draw_labels()

            out = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []
            outer_r = cfg.inner_radius_m + cfg.circulating_width_m
            return RoundaboutResult(
                success=True,
                svg=out,
                config=cfg,
                metadata={
                    "type": "ROUNDABOUT",
                    "variant": cfg.variant,
                    "entry_count": cfg.entry_count,
                    "traffic_side": cfg.traffic_side,
                    "inner_radius_m": cfg.inner_radius_m,
                    "outer_radius_m": outer_r,
                    "inscribed_circle_diameter_m": outer_r * 2,
                    "circulation": "clockwise" if cfg.traffic_side == "left" else "counter-clockwise",
                    # Conservative conflict-point counts (conceptual).
                    "conflict_points": 8 if cfg.entry_count == 4 else 6,
                    "primitives": primitives,
                },
            )
        except Exception as exc:
            return RoundaboutResult(
                success=False,
                svg="",
                config=self.config or RoundaboutConfig(),
                error=str(exc),
            )

    def _angles(self) -> list[float]:
        cfg = self.config
        base = 270.0
        step = 360.0 / max(1, cfg.entry_count)
        # Layout arms; draw in a consistent order independent of circulation.
        return [(base + i * step) % 360 for i in range(cfg.entry_count)]

    def _draw_roundabout(self) -> None:
        cfg = self.config
        svg = self.svg

        svg.begin_group("roundabout")
        outer_r = cfg.inner_radius_m + cfg.circulating_width_m
        svg.add_circle(0, 0, outer_r, style=RoadStyles.PAVEMENT)
        svg.add_circle(0, 0, cfg.inner_radius_m, style=RoadStyles.ISLAND)
        svg.end_group()

    def _draw_approaches(self) -> None:
        cfg = self.config
        svg = self.svg

        svg.begin_group("approaches")
        outer_r = cfg.inner_radius_m + cfg.circulating_width_m
        half_w = cfg.approach_width_m / 2.0

        for angle in self._angles():
            a = math.radians(angle)
            # Approach centerline endpoints.
            x0 = (outer_r + 2.0) * math.cos(a)
            y0 = (outer_r + 2.0) * math.sin(a)
            x1 = (outer_r + cfg.approach_length_m) * math.cos(a)
            y1 = (outer_r + cfg.approach_length_m) * math.sin(a)

            # Offset vector perpendicular to approach.
            p = a + math.pi / 2.0
            dx = half_w * math.cos(p)
            dy = half_w * math.sin(p)

            # Draw as a simple quad (pavement).
            points = [
                (x0 + dx, y0 + dy),
                (x1 + dx, y1 + dy),
                (x1 - dx, y1 - dy),
                (x0 - dx, y0 - dy),
            ]
            svg.add_polygon(points, style=RoadStyles.PAVEMENT)

        svg.end_group()

    def _draw_splitters(self) -> None:
        cfg = self.config
        svg = self.svg

        svg.begin_group("splitters")
        outer_r = cfg.inner_radius_m + cfg.circulating_width_m
        half_w = cfg.splitter_width_m / 2.0

        for angle in self._angles():
            a = math.radians(angle)
            x0 = (outer_r + 3.0) * math.cos(a)
            y0 = (outer_r + 3.0) * math.sin(a)
            x1 = (outer_r + 3.0 + cfg.splitter_length_m) * math.cos(a)
            y1 = (outer_r + 3.0 + cfg.splitter_length_m) * math.sin(a)

            p = a + math.pi / 2.0
            dx = half_w * math.cos(p)
            dy = half_w * math.sin(p)

            points = [
                (x0 + dx, y0 + dy),
                (x1 + dx, y1 + dy),
                (x1 - dx, y1 - dy),
                (x0 - dx, y0 - dy),
            ]
            svg.add_polygon(points, style=RoadStyles.ISLAND)

        svg.end_group()

    def _draw_arrows(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("arrows")

        outer_r = cfg.inner_radius_m + cfg.circulating_width_m
        r = cfg.inner_radius_m + cfg.circulating_width_m * 0.55
        # Place 8 arrows around the circulating lane.
        for i in range(8):
            ang = (i * 45.0) + 15.0
            a = math.radians(ang)
            x = r * math.cos(a)
            y = r * math.sin(a)
            # Tangent direction depends on circulation.
            dir_ang = ang + 90.0 if cfg.traffic_side == "right" else ang - 90.0
            d = math.radians(dir_ang)
            ax = x + 4.0 * math.cos(d)
            ay = y + 4.0 * math.sin(d)
            svg.add_arrow(x, y, ax, ay, head_size=4, style=Style(stroke="#FFFFFF", stroke_width=1.6))

        # Yield line stubs on each approach (visual hint).
        for angle in self._angles():
            a = math.radians(angle)
            p = a + math.pi / 2.0
            x = (outer_r + 2.0) * math.cos(a)
            y = (outer_r + 2.0) * math.sin(a)
            x1 = x + 7.0 * math.cos(p)
            y1 = y + 7.0 * math.sin(p)
            x2 = x - 7.0 * math.cos(p)
            y2 = y - 7.0 * math.sin(p)
            svg.add_line(x1, y1, x2, y2, style=Style(stroke="#FFFFFF", stroke_width=2.5, stroke_dasharray="5,5"))

        svg.end_group()

    def _draw_labels(self) -> None:
        cfg = self.config
        svg = self.svg
        svg.begin_group("labels")

        title = "MINI ROUNDABOUT" if cfg.variant == "mini" else "ROUNDABOUT"
        circ = "CLOCKWISE (LHT)" if cfg.traffic_side == "left" else "COUNTER-CLOCKWISE (RHT)"
        svg.add_text(-cfg.canvas_width / (2 * cfg.scale) + 12, -cfg.canvas_height / (2 * cfg.scale) + 18, title,
                     Style(stroke="#0f172a", font_size=14, text_anchor="start"))
        svg.add_text(-cfg.canvas_width / (2 * cfg.scale) + 12, -cfg.canvas_height / (2 * cfg.scale) + 34, circ,
                     Style(stroke="#475569", font_size=10, text_anchor="start"))

        svg.end_group()
