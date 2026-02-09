"""
AXIOM Urban V2.0 - Diverging Diamond Interchange (DDI) Generator

Generates SVG visualizations for Diverging Diamond Interchange designs.
DDI is an innovative interchange design that reduces conflict points and
improves traffic flow by temporarily shifting vehicles to the left side.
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
class DDIConfig:
    """Configuration for DDI generation."""
    
    # Lane configuration
    lane_count: int = 4  # Total lanes per direction (2 through + 2 turning)
    lane_width_m: float = 3.5  # Standard lane width
    
    # Geometry
    crossing_angle_deg: float = 30  # Angle of crossover
    weaving_length_m: float = 200  # Length of weaving section
    approach_length_m: float = 150  # Length of approach lanes
    
    # Bridge/overpass
    bridge_width_m: float = 15  # Width of bridge crossing
    bridge_length_m: float = 100  # Length of bridge
    
    # Islands and median
    median_width_m: float = 5  # Center median width
    island_width_m: float = 3  # Splitter island width

    # Dimension callouts (concept defaults; verify with survey + design standards)
    island_nose_radius_m: float = 7.5  # ~25 ft typical nose radius
    ramp_merge_taper_m: float = 30.0   # Concept taper length for merge areas
    
    # Additional features
    include_crosswalks: bool = True
    include_signals: bool = True
    include_dimensions: bool = True
    
    # Visual settings
    scale: float = 2.0  # Pixels per meter
    canvas_width: int = 1000
    canvas_height: int = 800


@dataclass
class DDIResult:
    """Result from DDI generation."""
    
    success: bool
    svg: str
    config: DDIConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class DDIGenerator:
    """
    Generator for Diverging Diamond Interchange (DDI) layouts.
    
    A DDI temporarily shifts traffic to the left side of the road at
    an interchange, eliminating left-turn conflicts with opposing traffic.
    
    Key features:
    - Two crossover points where traffic switches sides
    - Reduced conflict points (14 vs 26 in conventional diamond)
    - Free-flow left turns onto the freeway
    - Pedestrian crossings only need to cross traffic in one direction
    
    Usage:
        gen = DDIGenerator()
        result = gen.generate(lane_count=4, weaving_length_m=200)
        svg_string = result.svg
    """
    
    def __init__(self):
        self.svg: SVGGenerator | None = None
        self.config: DDIConfig | None = None
    
    def generate(
        self,
        lane_count: int = 4,
        crossing_angle: float = 30,
        weaving_length_m: float = 200,
        include_dimensions: bool = True,
        record_primitives: bool = False,
        **kwargs,
    ) -> DDIResult:
        """
        Generate a DDI layout SVG.
        
        Args:
            lane_count: Total lanes per direction
            crossing_angle: Angle of crossover in degrees
            weaving_length_m: Length of weaving section
            include_dimensions: Include dimension annotations
            **kwargs: Additional configuration options
        
        Returns:
            DDIResult with SVG string and metadata
        """
        try:
            # Build configuration
            self.config = DDIConfig(
                lane_count=lane_count,
                crossing_angle_deg=crossing_angle,
                weaving_length_m=weaving_length_m,
                include_dimensions=include_dimensions,
                **{k: v for k, v in kwargs.items() if hasattr(DDIConfig, k)},
            )
            
            # Initialize SVG
            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#E8E8E8",
                scale=self.config.scale,
                record_primitives=record_primitives,
            )
            
            # Draw components in order (back to front)
            self._draw_overpass()
            self._draw_main_road()
            self._draw_crossovers()
            self._draw_islands()
            self._draw_lane_markings()
            
            if self.config.include_crosswalks:
                self._draw_crosswalks()
            
            if self.config.include_signals:
                self._draw_signals()
            
            if self.config.include_dimensions:
                self._draw_dimensions()
            
            self._draw_annotations()
            
            # Render SVG
            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []
             
            return DDIResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "DDI",
                    "lane_count": lane_count,
                    "crossing_angle_deg": crossing_angle,
                    "weaving_length_m": weaving_length_m,
                    "conflict_points": 14,  # DDI reduces from 26 to 14
                    "pedestrian_crossings": 4,
                    "primitives": primitives,
                },
            )
        
        except Exception as e:
            return DDIResult(
                success=False,
                svg="",
                config=self.config or DDIConfig(),
                error=str(e),
            )
    
    def _draw_overpass(self) -> None:
        """Draw the bridge/overpass structure."""
        cfg = self.config
        
        # Bridge rectangle (freeway passing over)
        bridge_y = cfg.bridge_width_m / 2
        
        self.svg.begin_group("overpass")
        
        # Bridge shadow
        shadow_offset = 3
        self.svg.add_rect(
            -cfg.bridge_length_m / 2 + shadow_offset,
            -bridge_y - shadow_offset,
            cfg.bridge_length_m,
            cfg.bridge_width_m,
            style=Style(fill="#999999", stroke="none", opacity=0.3),
        )
        
        # Bridge surface
        self.svg.add_rect(
            -cfg.bridge_length_m / 2,
            -bridge_y,
            cfg.bridge_length_m,
            cfg.bridge_width_m,
            style=Style(fill="#555555", stroke="#333333", stroke_width=2),
        )
        
        # Bridge lane markings
        for i in range(1, 4):  # 4-lane bridge
            y_offset = -bridge_y + i * (cfg.bridge_width_m / 4)
            self.svg.add_line(
                -cfg.bridge_length_m / 2 + 5,
                y_offset,
                cfg.bridge_length_m / 2 - 5,
                y_offset,
                style=RoadStyles.LANE_LINE,
            )
        
        # Bridge label
        self.svg.add_text(0, 0, "FREEWAY OVERPASS", Style(stroke="#FFFFFF", font_size=10))
        
        self.svg.end_group()
    
    def _draw_main_road(self) -> None:
        """Draw the main arterial road surface."""
        cfg = self.config
        
        total_width = cfg.lane_count * cfg.lane_width_m + cfg.median_width_m
        half_length = cfg.weaving_length_m / 2 + cfg.approach_length_m
        
        self.svg.begin_group("main_road")
        
        # Approach sections (outside DDI)
        # Left approach
        self.svg.add_rect(
            -half_length - 50,
            -total_width / 2,
            50,
            total_width,
            style=RoadStyles.ASPHALT,
        )
        
        # Right approach
        self.svg.add_rect(
            half_length,
            -total_width / 2,
            50,
            total_width,
            style=RoadStyles.ASPHALT,
        )
        
        # Main DDI road surface
        self.svg.add_rect(
            -half_length,
            -total_width / 2,
            half_length * 2,
            total_width,
            style=RoadStyles.PAVEMENT,
        )
        
        self.svg.end_group()
    
    def _draw_crossovers(self) -> None:
        """Draw the crossover sections where traffic switches sides."""
        cfg = self.config
        
        half_weave = cfg.weaving_length_m / 2
        crossing_offset = cfg.bridge_length_m / 2 + 20  # Distance from bridge
        
        self.svg.begin_group("crossovers")
        
        # Calculate crossover geometry
        lane_width = cfg.lane_width_m
        angle_rad = math.radians(cfg.crossing_angle_deg)
        shift = cfg.lane_count * lane_width * math.tan(angle_rad)
        
        # Left crossover zone
        left_x = -crossing_offset - shift
        
        # Draw crossover transition zones (highlighted)
        crossover_style = Style(
            fill="#886644",
            stroke="#664422",
            stroke_width=1,
            opacity=0.5,
        )
        
        # Left crossover polygon
        left_points = [
            (left_x - 20, -cfg.lane_count * lane_width / 2),
            (left_x + 20, cfg.lane_count * lane_width / 2),
            (left_x + 40, cfg.lane_count * lane_width / 2),
            (left_x, -cfg.lane_count * lane_width / 2),
        ]
        self.svg.add_polyline(left_points, crossover_style, closed=True)
        
        # Right crossover polygon
        right_x = crossing_offset + shift
        right_points = [
            (right_x - 20, cfg.lane_count * lane_width / 2),
            (right_x + 20, -cfg.lane_count * lane_width / 2),
            (right_x + 40, -cfg.lane_count * lane_width / 2),
            (right_x, cfg.lane_count * lane_width / 2),
        ]
        self.svg.add_polyline(right_points, crossover_style, closed=True)
        
        self.svg.end_group()
    
    def _draw_islands(self) -> None:
        """Draw splitter islands and median."""
        cfg = self.config
        
        half_weave = cfg.weaving_length_m / 2
        island_style = RoadStyles.ISLAND
        
        self.svg.begin_group("islands")
        
        # Center median (in weaving section)
        median_length = cfg.bridge_length_m - 10
        self.svg.add_rect(
            -median_length / 2,
            -cfg.island_width_m / 2,
            median_length,
            cfg.island_width_m,
            style=island_style,
            rx=2,
            ry=2,
        )
        
        # Left splitter island (before left crossover)
        left_island_x = -cfg.bridge_length_m / 2 - 40
        self.svg.add_polyline(
            [
                (left_island_x, -cfg.island_width_m / 2),
                (left_island_x - 30, -cfg.island_width_m / 2 - 5),
                (left_island_x - 30, cfg.island_width_m / 2 + 5),
                (left_island_x, cfg.island_width_m / 2),
            ],
            style=island_style,
            closed=True,
        )
        
        # Right splitter island (after right crossover)
        right_island_x = cfg.bridge_length_m / 2 + 40
        self.svg.add_polyline(
            [
                (right_island_x, cfg.island_width_m / 2),
                (right_island_x + 30, cfg.island_width_m / 2 + 5),
                (right_island_x + 30, -cfg.island_width_m / 2 - 5),
                (right_island_x, -cfg.island_width_m / 2),
            ],
            style=island_style,
            closed=True,
        )
        
        self.svg.end_group()
    
    def _draw_lane_markings(self) -> None:
        """Draw lane lines and edge lines."""
        cfg = self.config
        
        half_length = cfg.weaving_length_m / 2 + cfg.approach_length_m
        lane_width = cfg.lane_width_m
        
        self.svg.begin_group("lane_markings")
        
        # Edge lines (white, solid)
        road_half_width = (cfg.lane_count * lane_width + cfg.median_width_m) / 2
        
        # Top edge
        self.svg.add_line(
            -half_length,
            road_half_width,
            half_length,
            road_half_width,
            style=RoadStyles.EDGE_LINE,
        )
        
        # Bottom edge
        self.svg.add_line(
            -half_length,
            -road_half_width,
            half_length,
            -road_half_width,
            style=RoadStyles.EDGE_LINE,
        )
        
        # Lane lines (white, dashed) - outside weaving section
        for direction in [1, -1]:  # Positive = top half, negative = bottom half
            base_y = direction * cfg.median_width_m / 2
            for lane in range(1, cfg.lane_count // 2):
                y = base_y + direction * lane * lane_width
                
                # Left approach
                self.svg.add_line(
                    -half_length,
                    y,
                    -cfg.weaving_length_m / 2 - 20,
                    y,
                    style=RoadStyles.LANE_LINE,
                )
                
                # Right approach
                self.svg.add_line(
                    cfg.weaving_length_m / 2 + 20,
                    y,
                    half_length,
                    y,
                    style=RoadStyles.LANE_LINE,
                )
        
        # Center line (yellow, double)
        center_line_style = RoadStyles.CENTER_LINE
        for offset in [-1, 1]:
            y = offset * 0.5
            self.svg.add_line(
                -half_length,
                y,
                half_length,
                y,
                style=center_line_style,
            )
        
        self.svg.end_group()
    
    def _draw_crosswalks(self) -> None:
        """Draw pedestrian crosswalks."""
        cfg = self.config
        
        crossing_offset = cfg.bridge_length_m / 2 + 15
        road_half_width = (cfg.lane_count * cfg.lane_width_m + cfg.median_width_m) / 2
        
        self.svg.begin_group("crosswalks")
        
        crosswalk_width = 3
        stripe_spacing = 1.5
        
        # Four crosswalks at DDI (one direction at a time)
        crosswalk_positions = [
            (-crossing_offset, "top"),
            (-crossing_offset, "bottom"),
            (crossing_offset, "top"),
            (crossing_offset, "bottom"),
        ]
        
        for x, position in crosswalk_positions:
            if position == "top":
                y_start = road_half_width - crosswalk_width
                y_end = road_half_width
            else:
                y_start = -road_half_width
                y_end = -road_half_width + crosswalk_width
            
            # Draw zebra stripes
            num_stripes = 6
            for i in range(num_stripes):
                stripe_x = x - (num_stripes / 2 - i) * stripe_spacing
                self.svg.add_line(
                    stripe_x,
                    y_start,
                    stripe_x,
                    y_end,
                    style=RoadStyles.CROSSWALK,
                )
        
        self.svg.end_group()
    
    def _draw_signals(self) -> None:
        """Draw traffic signal locations."""
        cfg = self.config
        
        crossing_offset = cfg.bridge_length_m / 2 + 25
        road_half_width = (cfg.lane_count * cfg.lane_width_m + cfg.median_width_m) / 2
        
        self.svg.begin_group("signals")
        
        signal_positions = [
            (-crossing_offset, road_half_width + 5),
            (-crossing_offset, -road_half_width - 5),
            (crossing_offset, road_half_width + 5),
            (crossing_offset, -road_half_width - 5),
        ]
        
        signal_size = 3
        
        for x, y in signal_positions:
            # Signal pole
            self.svg.add_circle(x, y, signal_size, style=Style(fill="#333333", stroke="none"))
            
            # Signal head representation
            for i, color_style in enumerate([
                RoadStyles.SIGNAL_RED,
                RoadStyles.SIGNAL_YELLOW,
                RoadStyles.SIGNAL_GREEN,
            ]):
                offset_y = y + (i - 1) * 2.5 * (1 if y > 0 else -1)
                self.svg.add_circle(
                    x,
                    offset_y,
                    1,
                    style=color_style,
                )
        
        self.svg.end_group()
    
    def _draw_dimensions(self) -> None:
        """Draw dimension annotations."""
        cfg = self.config
        
        road_half_width = (cfg.lane_count * cfg.lane_width_m + cfg.median_width_m) / 2
        
        self.svg.begin_group("dimensions")
        
        # Weaving length dimension
        self.svg.add_dimension(
            -cfg.weaving_length_m / 2,
            road_half_width + 20,
            cfg.weaving_length_m / 2,
            road_half_width + 20,
            f"{cfg.weaving_length_m}m",
            offset=10,
        )
        
        # Lane width dimension
        self.svg.add_dimension(
            -cfg.weaving_length_m / 2 - 20,
            0,
            -cfg.weaving_length_m / 2 - 20,
            cfg.lane_width_m,
            f"{cfg.lane_width_m}m",
            offset=10,
        )
        
        # Bridge length dimension
        self.svg.add_dimension(
            -cfg.bridge_length_m / 2,
            -road_half_width - 20,
            cfg.bridge_length_m / 2,
            -road_half_width - 20,
            f"Bridge: {cfg.bridge_length_m}m",
            offset=10,
        )

        # Concept callouts (dimensioned notes; not tied to a specific drawn arc in this simplified layout)
        self.svg.add_text(
            cfg.bridge_length_m / 2 + 30,
            -road_half_width - 35,
            f"Nose radius (typ): {cfg.island_nose_radius_m} m",
            Style(stroke="#555555", font_size=8),
        )
        self.svg.add_text(
            cfg.bridge_length_m / 2 + 30,
            -road_half_width - 48,
            f"Merge taper (typ): {cfg.ramp_merge_taper_m} m",
            Style(stroke="#555555", font_size=8),
        )
        
        self.svg.end_group()
    
    def _draw_annotations(self) -> None:
        """Draw labels and annotations."""
        cfg = self.config
        
        road_half_width = (cfg.lane_count * cfg.lane_width_m + cfg.median_width_m) / 2
        
        self.svg.begin_group("annotations")
        
        # Title
        self.svg.add_text(
            0,
            road_half_width + 60,
            "DIVERGING DIAMOND INTERCHANGE (DDI)",
            Style(stroke="#333333", font_size=14),
        )
        
        # Direction arrows
        arrow_y = road_half_width + 40
        self.svg.add_arrow(
            -cfg.weaving_length_m / 2,
            arrow_y,
            cfg.weaving_length_m / 2,
            arrow_y,
            head_size=8,
            style=Style(stroke="#666666", stroke_width=1),
        )
        self.svg.add_text(
            0,
            arrow_y - 5,
            "Traffic Flow",
            Style(stroke="#666666", font_size=8),
        )
        
        # North arrow
        self.svg.add_compass(
            cfg.weaving_length_m / 2 + 50,
            road_half_width + 40,
            size=20,
        )
        
        # Scale bar
        self.svg.add_scale_bar(
            -cfg.weaving_length_m / 2,
            -road_half_width - 50,
            length_m=50,
        )
        
        # Legend
        legend_x = -cfg.weaving_length_m / 2 - 30
        legend_y = road_half_width + 30
        
        self.svg.add_text(
            legend_x,
            legend_y,
            f"Lanes: {cfg.lane_count}",
            Style(stroke="#333333", font_size=9),
        )
        self.svg.add_text(
            legend_x,
            legend_y - 12,
            f"Crossing Angle: {cfg.crossing_angle_deg} deg",
            Style(stroke="#333333", font_size=9),
        )
        self.svg.add_text(
            legend_x,
            legend_y - 24,
            f"Nose radius (typ): {cfg.island_nose_radius_m} m",
            Style(stroke="#333333", font_size=9),
        )
        self.svg.add_text(
            legend_x,
            legend_y - 36,
            f"Merge taper (typ): {cfg.ramp_merge_taper_m} m",
            Style(stroke="#333333", font_size=9),
        )
        
        self.svg.end_group()
