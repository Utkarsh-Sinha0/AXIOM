"""
AXIOM Urban V2.0 - Turbo Roundabout Generator

Generates SVG visualizations for Turbo Roundabout designs.
Turbo roundabouts use spiral lane geometry to guide drivers to the
correct exit lane, reducing weaving conflicts and improving safety.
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
class TurboConfig:
    """Configuration for Turbo Roundabout generation."""
    
    # Geometry
    inner_radius_m: float = 25  # Central island radius
    lane_width_m: float = 4.5  # Roundabout lane width (wider than normal)
    entry_count: int = 4  # Number of entries (3, 4, or 5)
    
    # Spiral parameters
    spiral_growth_m: float = 4.5  # Radius increase per lane per quarter turn
    lane_count: int = 2  # Number of circulating lanes
    
    # Entry/exit geometry
    entry_width_m: float = 4.0  # Entry lane width
    exit_width_m: float = 4.0  # Exit lane width
    entry_radius_m: float = 15  # Entry curve radius
    exit_radius_m: float = 20  # Exit curve radius
    approach_length_m: float = 50  # Approach road length
    
    # Islands
    splitter_length_m: float = 25  # Splitter island length
    splitter_width_m: float = 3  # Splitter island width
    
    # Visual settings
    include_markings: bool = True
    include_arrows: bool = True
    include_dimensions: bool = True

    # Jurisdiction / driving side:
    # - "left"  -> clockwise circulation
    # - "right" -> counter-clockwise circulation
    traffic_side: str = "left"
    
    scale: float = 3.0
    canvas_width: int = 900
    canvas_height: int = 900


@dataclass
class TurboResult:
    """Result from Turbo Roundabout generation."""
    
    success: bool
    svg: str
    config: TurboConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class TurboRoundaboutGenerator:
    """
    Generator for Turbo Roundabout layouts.
    
    A Turbo Roundabout is a modern roundabout design where:
    - Lanes are spiralled outward, guiding drivers to correct exit
    - Physical lane dividers prevent lane changes within the roundabout
    - Reduced conflict points compared to conventional multi-lane roundabouts
    - Improved capacity and safety over standard roundabouts
    
    Key features:
    - Spiral geometry with increasing radius
    - Raised lane dividers (kerbs)
    - Truck apron around central island
    - Deflection design for speed control
    
    Usage:
        gen = TurboRoundaboutGenerator()
        result = gen.generate(inner_radius_m=25, entry_count=4)
        svg_string = result.svg
    """
    
    def __init__(self):
        self.svg: SVGGenerator | None = None
        self.config: TurboConfig | None = None
    
    def generate(
        self,
        inner_radius_m: float = 25,
        lane_width_m: float = 4.5,
        entry_count: int = 4,
        include_dimensions: bool = True,
        traffic_side: str = "left",
        record_primitives: bool = False,
        **kwargs,
    ) -> TurboResult:
        """
        Generate a Turbo Roundabout layout SVG.
        
        Args:
            inner_radius_m: Central island radius
            lane_width_m: Lane width
            entry_count: Number of entries (3, 4, or 5)
            include_dimensions: Include dimension annotations
            **kwargs: Additional configuration options
        
        Returns:
            TurboResult with SVG string and metadata
        """
        try:
            # Validate entry count
            if entry_count < 3 or entry_count > 5:
                return TurboResult(
                    success=False,
                    svg="",
                    config=TurboConfig(),
                    error=f"entry_count must be 3, 4, or 5, got {entry_count}",
                )
            
            # Build configuration
            self.config = TurboConfig(
                inner_radius_m=inner_radius_m,
                lane_width_m=lane_width_m,
                entry_count=entry_count,
                include_dimensions=include_dimensions,
                traffic_side=(traffic_side if traffic_side in {"left", "right"} else "left"),
                **{k: v for k, v in kwargs.items() if hasattr(TurboConfig, k)},
            )
            
            # Initialize SVG
            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#D4E4D4",  # Light green background
                scale=self.config.scale,
                record_primitives=record_primitives,
            )
            
            # Draw components in order (back to front)
            self._draw_pavement()
            self._draw_central_island()
            self._draw_spiral_lanes()
            self._draw_lane_dividers()
            self._draw_entries_and_exits()
            self._draw_splitter_islands()
            
            if self.config.include_markings:
                self._draw_lane_markings()
            
            if self.config.include_arrows:
                self._draw_direction_arrows()
            
            if self.config.include_dimensions:
                self._draw_dimensions()
            
            self._draw_annotations()
            
            # Render SVG
            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []
            
            # Calculate outer radius
            outer_radius = (
                inner_radius_m + 
                self.config.lane_count * lane_width_m + 
                self.config.lane_count * self.config.spiral_growth_m / 2
            )
            
            return TurboResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "TURBO",
                    "inner_radius_m": inner_radius_m,
                    "outer_radius_m": outer_radius,
                    "entry_count": entry_count,
                    "lane_count": self.config.lane_count,
                    "inscribed_circle_diameter_m": outer_radius * 2,
                    "conflict_points": 8 if entry_count == 4 else 6,
                    "capacity_pcu_hr": 3500 if entry_count == 4 else 2800,
                    "primitives": primitives,
                },
            )
        
        except Exception as e:
            return TurboResult(
                success=False,
                svg="",
                config=self.config or TurboConfig(),
                error=str(e),
            )
    
    def _get_entry_angles(self) -> list[float]:
        """Get the angles for each entry arm in degrees."""
        n = self.config.entry_count
        base = 270.0
        step = 360.0 / max(1, n)
        # RHT: counter-clockwise circulation; LHT: clockwise circulation.
        if getattr(self.config, "traffic_side", "left") == "right":
            return [(base + i * step) % 360 for i in range(n)]
        return [(base - i * step) % 360 for i in range(n)]
    
    def _draw_pavement(self) -> None:
        """Draw the main circulatory pavement."""
        cfg = self.config
        
        self.svg.begin_group("pavement")
        
        # Outer radius calculation (includes spiral growth)
        outer_r = cfg.inner_radius_m + cfg.lane_count * cfg.lane_width_m + 5
        
        # Main circulatory area
        self.svg.add_circle(0, 0, outer_r, style=RoadStyles.PAVEMENT)
        
        self.svg.end_group()
    
    def _draw_central_island(self) -> None:
        """Draw the central island with truck apron."""
        cfg = self.config
        
        self.svg.begin_group("central_island")
        
        # Truck apron (slightly textured/hatched appearance)
        apron_width = 2
        apron_radius = cfg.inner_radius_m + apron_width
        self.svg.add_circle(
            0, 0, apron_radius,
            style=Style(fill="#888888", stroke="#666666", stroke_width=2),
        )
        
        # Central island (landscaped area)
        self.svg.add_circle(
            0, 0, cfg.inner_radius_m,
            style=Style(fill="#448844", stroke="#336633", stroke_width=3),
        )
        
        # Decorative center
        self.svg.add_circle(
            0, 0, cfg.inner_radius_m - 5,
            style=Style(fill="#66AA66", stroke="none"),
        )
        
        # Center point
        self.svg.add_circle(
            0, 0, 2,
            style=Style(fill="#333333", stroke="none"),
        )
        
        self.svg.end_group()
    
    def _draw_spiral_lanes(self) -> None:
        """Draw the spiral lane geometry (characteristic of turbo roundabouts)."""
        cfg = self.config
        
        self.svg.begin_group("spiral_lanes")
        
        # Turbo roundabouts have spiral geometry
        # Inner lane has smaller radius, outer lane has larger radius
        # Radius increases as you go around
        
        # Draw spiral lane boundaries
        for lane_idx in range(cfg.lane_count + 1):  # +1 for outer edge
            base_radius = cfg.inner_radius_m + 3 + lane_idx * cfg.lane_width_m
            
            # Draw spiral arc segments
            for segment in range(8):  # 8 segments of 45 degrees each
                start_angle = segment * 45
                end_angle = (segment + 1) * 45
                
                # Spiral: radius increases slightly each segment
                growth = (cfg.spiral_growth_m / 8) * segment * (lane_idx / cfg.lane_count)
                r = base_radius + growth
                
                if lane_idx == 0 or lane_idx == cfg.lane_count:
                    # Inner and outer edges are solid
                    style = RoadStyles.EDGE_LINE
                else:
                    # Lane dividers
                    style = Style(
                        stroke="#CCCCCC",
                        stroke_width=2,
                        fill="none",
                    )
                
                self.svg.add_arc(0, 0, r, start_angle, end_angle, style)
        
        self.svg.end_group()
    
    def _draw_lane_dividers(self) -> None:
        """Draw raised lane dividers (kerbs) between spiral lanes."""
        cfg = self.config
        
        self.svg.begin_group("lane_dividers")
        
        # Turbo roundabouts have physical lane dividers
        # These are short raised kerbs that prevent lane changes
        
        divider_style = Style(
            fill="#AAAAAA",
            stroke="#888888",
            stroke_width=1,
        )
        
        entry_angles = self._get_entry_angles()
        
        # Draw dividers between entry/exit zones
        for angle in entry_angles:
            # Calculate divider positions
            # Dividers are placed to guide traffic
            
            for lane_idx in range(cfg.lane_count - 1):
                base_r = cfg.inner_radius_m + 5 + (lane_idx + 1) * cfg.lane_width_m
                
                # Divider arc (short segment after each entry)
                start_angle = angle + 30
                end_angle = angle + 70
                
                # Draw thicker arc for divider
                self.svg.add_arc(
                    0, 0, base_r, start_angle, end_angle,
                    style=Style(
                        stroke="#999999",
                        stroke_width=4,
                        fill="none",
                    ),
                )
        
        self.svg.end_group()
    
    def _draw_entries_and_exits(self) -> None:
        """Draw entry and exit approaches."""
        cfg = self.config
        
        self.svg.begin_group("entries_exits")
        
        outer_r = cfg.inner_radius_m + cfg.lane_count * cfg.lane_width_m + 5
        entry_angles = self._get_entry_angles()
        
        approach_style = RoadStyles.PAVEMENT
        
        for i, angle in enumerate(entry_angles):
            angle_rad = math.radians(angle)
            
            # Entry approach road
            # Start point (at roundabout edge)
            start_x = outer_r * math.cos(angle_rad)
            start_y = outer_r * math.sin(angle_rad)
            
            # End point (extended outward)
            end_x = (outer_r + cfg.approach_length_m) * math.cos(angle_rad)
            end_y = (outer_r + cfg.approach_length_m) * math.sin(angle_rad)
            
            # Calculate perpendicular for road width
            perp_angle = angle_rad + math.pi / 2
            road_half_width = (cfg.entry_width_m + cfg.exit_width_m) / 2
            
            dx = road_half_width * math.cos(perp_angle)
            dy = road_half_width * math.sin(perp_angle)
            
            # Draw approach as polygon
            approach_points = [
                (start_x - dx, start_y - dy),
                (start_x + dx, start_y + dy),
                (end_x + dx * 1.2, end_y + dy * 1.2),  # Slightly wider at end
                (end_x - dx * 1.2, end_y - dy * 1.2),
            ]
            
            self.svg.add_polyline(approach_points, approach_style, closed=True)
            
            # Draw center line on approach
            self.svg.add_line(
                start_x, start_y,
                end_x, end_y,
                style=RoadStyles.CENTER_LINE,
            )
            
            # Edge lines
            self.svg.add_line(
                start_x - dx, start_y - dy,
                end_x - dx * 1.2, end_y - dy * 1.2,
                style=RoadStyles.EDGE_LINE,
            )
            self.svg.add_line(
                start_x + dx, start_y + dy,
                end_x + dx * 1.2, end_y + dy * 1.2,
                style=RoadStyles.EDGE_LINE,
            )
        
        self.svg.end_group()
    
    def _draw_splitter_islands(self) -> None:
        """Draw splitter islands on approaches."""
        cfg = self.config
        
        self.svg.begin_group("splitter_islands")
        
        outer_r = cfg.inner_radius_m + cfg.lane_count * cfg.lane_width_m + 5
        entry_angles = self._get_entry_angles()
        
        island_style = RoadStyles.ISLAND
        
        for angle in entry_angles:
            angle_rad = math.radians(angle)
            
            # Island starts just outside the circulatory
            island_start = outer_r + 5
            island_end = island_start + cfg.splitter_length_m
            
            # Island center line
            start_x = island_start * math.cos(angle_rad)
            start_y = island_start * math.sin(angle_rad)
            end_x = island_end * math.cos(angle_rad)
            end_y = island_end * math.sin(angle_rad)
            
            # Perpendicular for width
            perp_angle = angle_rad + math.pi / 2
            half_width = cfg.splitter_width_m / 2
            
            dx = half_width * math.cos(perp_angle)
            dy = half_width * math.sin(perp_angle)
            
            # Draw teardrop-shaped island
            nose_x = island_start * math.cos(angle_rad)
            nose_y = island_start * math.sin(angle_rad)
            
            island_points = [
                (nose_x, nose_y),  # Pointed nose
                (end_x - dx, end_y - dy),
                (end_x + dx, end_y + dy),
            ]
            
            self.svg.add_polyline(island_points, island_style, closed=True)
        
        self.svg.end_group()
    
    def _draw_lane_markings(self) -> None:
        """Draw lane markings within the roundabout."""
        cfg = self.config
        
        self.svg.begin_group("lane_markings")
        
        # Yield lines at entries
        entry_angles = self._get_entry_angles()
        outer_r = cfg.inner_radius_m + cfg.lane_count * cfg.lane_width_m + 3
        
        for angle in entry_angles:
            angle_rad = math.radians(angle)
            
            # Yield line perpendicular to approach
            perp_angle = angle_rad + math.pi / 2
            
            x1 = outer_r * math.cos(angle_rad) + 5 * math.cos(perp_angle)
            y1 = outer_r * math.sin(angle_rad) + 5 * math.sin(perp_angle)
            x2 = outer_r * math.cos(angle_rad) - 5 * math.cos(perp_angle)
            y2 = outer_r * math.sin(angle_rad) - 5 * math.sin(perp_angle)
            
            # Dashed yield line
            self.svg.add_line(
                x1, y1, x2, y2,
                style=Style(
                    stroke="#FFFFFF",
                    stroke_width=3,
                    stroke_dasharray="5,5",
                ),
            )
        
        self.svg.end_group()
    
    def _draw_direction_arrows(self) -> None:
        """Draw direction arrows in lanes."""
        cfg = self.config
        
        self.svg.begin_group("arrows")
        
        entry_angles = self._get_entry_angles()
        
        # Draw circulating arrows
        for lane_idx in range(cfg.lane_count):
            r = cfg.inner_radius_m + 5 + (lane_idx + 0.5) * cfg.lane_width_m
            
            for segment in range(cfg.entry_count * 2):  # 2 arrows per quadrant
                angle = segment * (360 / (cfg.entry_count * 2)) + 20
                angle_rad = math.radians(angle)
                
                # Arrow position
                x = r * math.cos(angle_rad)
                y = r * math.sin(angle_rad)
                
                # Arrow direction (tangent to circle)
                dir_angle = angle + 90 if cfg.traffic_side == "right" else angle - 90
                
                # Draw chevron arrow
                arrow_size = 3
                dir_rad = math.radians(dir_angle)
                
                ax = x + arrow_size * math.cos(dir_rad)
                ay = y + arrow_size * math.sin(dir_rad)
                
                self.svg.add_arrow(
                    x, y, ax, ay,
                    head_size=4,
                    style=Style(stroke="#FFFFFF", stroke_width=1.5),
                )
        
        self.svg.end_group()
    
    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        
        self.svg.begin_group("dimensions")
        
        outer_r = cfg.inner_radius_m + cfg.lane_count * cfg.lane_width_m + 5
        
        # Inner radius dimension
        self.svg.add_line(
            0, 0,
            cfg.inner_radius_m, 0,
            style=RoadStyles.DIMENSION,
        )
        self.svg.add_text(
            cfg.inner_radius_m / 2, 3,
            f"R={cfg.inner_radius_m}m",
            Style(stroke="#0066CC", font_size=8),
        )
        
        # Outer radius dimension
        self.svg.add_line(
            0, 0,
            -outer_r, 0,
            style=RoadStyles.DIMENSION,
        )
        self.svg.add_text(
            -outer_r / 2, 3,
            f"R={outer_r:.1f}m",
            Style(stroke="#0066CC", font_size=8),
        )
        
        # Inscribed circle diameter
        self.svg.add_dimension(
            -outer_r, -outer_r - 15,
            outer_r, -outer_r - 15,
            f"ICD: {outer_r * 2:.0f}m",
            offset=10,
        )
        
        # Lane width
        lane_r = cfg.inner_radius_m + 5
        self.svg.add_text(
            0, lane_r + cfg.lane_width_m / 2,
            f"Lane: {cfg.lane_width_m}m",
            Style(stroke="#333333", font_size=7),
        )
        
        self.svg.end_group()
    
    def _draw_annotations(self) -> None:
        """Draw labels and annotations."""
        cfg = self.config
        
        outer_r = cfg.inner_radius_m + cfg.lane_count * cfg.lane_width_m + 5
        
        self.svg.begin_group("annotations")
        
        # Title
        self.svg.add_text(
            0,
            outer_r + cfg.approach_length_m + 25,
            "TURBO ROUNDABOUT",
            Style(stroke="#333333", font_size=14),
        )
        
        # Entry labels
        entry_angles = self._get_entry_angles()
        directions = ["S", "W", "N", "E"][:cfg.entry_count]  # Approximate directions
        
        for i, angle in enumerate(entry_angles):
            angle_rad = math.radians(angle)
            label_r = outer_r + cfg.approach_length_m + 10
            
            x = label_r * math.cos(angle_rad)
            y = label_r * math.sin(angle_rad)
            
            if i < len(directions):
                self.svg.add_text(
                    x, y,
                    directions[i],
                    Style(stroke="#666666", font_size=12),
                )
        
        # North arrow
        self.svg.add_compass(
            outer_r + cfg.approach_length_m,
            outer_r + cfg.approach_length_m,
            size=20,
        )
        
        # Scale bar
        self.svg.add_scale_bar(
            -outer_r - 20,
            -outer_r - cfg.approach_length_m - 10,
            length_m=20,
        )
        
        # Legend
        self.svg.add_text(
            -outer_r - 30,
            outer_r,
            f"Entries: {cfg.entry_count}",
            Style(stroke="#333333", font_size=9),
        )
        self.svg.add_text(
            -outer_r - 30,
            outer_r - 12,
            f"Lanes: {cfg.lane_count}",
            Style(stroke="#333333", font_size=9),
        )
        
        self.svg.end_group()
