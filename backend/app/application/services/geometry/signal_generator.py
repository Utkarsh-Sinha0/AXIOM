"""
AXIOM Urban V2.0 - Signal Optimization Diagram Generator

Generates SVG visualizations for traffic signal timing diagrams.
Shows phase sequences, timing splits, and movement allocations.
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
class SignalPhase:
    """A single signal phase with movements and timing."""
    
    name: str
    duration_sec: int
    movements: list[str]  # e.g., ["N-S", "S-N"] for through movements
    green_time_sec: int = 0
    yellow_time_sec: int = 3
    all_red_sec: int = 2
    pedestrian: bool = False
    protected_left: bool = False
    
    def __post_init__(self):
        if self.green_time_sec == 0:
            self.green_time_sec = self.duration_sec - self.yellow_time_sec - self.all_red_sec


@dataclass
class SignalConfig:
    """Configuration for signal timing diagram generation."""
    
    phases: list[SignalPhase] = field(default_factory=list)
    cycle_time_sec: int = 90
    
    # Intersection geometry
    approach_count: int = 4  # 3-way or 4-way
    lane_count_per_approach: int = 3  # lanes per approach
    
    # Display options
    show_timing_bar: bool = True
    show_phase_diagram: bool = True
    show_intersection_view: bool = True
    show_movement_arrows: bool = True
    
    # Visual settings
    scale: float = 2.0
    canvas_width: int = 1000
    canvas_height: int = 800


@dataclass
class SignalResult:
    """Result from Signal Diagram generation."""
    
    success: bool
    svg: str
    config: SignalConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class SignalDiagramGenerator:
    """
    Generator for Traffic Signal Timing Diagrams.
    
    Creates visualizations that show:
    - Ring-barrier diagram with phase sequences
    - Timing bar showing green/yellow/red splits
    - Intersection view with active movements
    - Pedestrian phases
    
    Follows NEMA (National Electrical Manufacturers Association)
    standard phase numbering and timing conventions.
    
    Usage:
        gen = SignalDiagramGenerator()
        phases = [
            SignalPhase(name="Phase 1", duration_sec=30, movements=["N-S", "S-N"]),
            SignalPhase(name="Phase 2", duration_sec=25, movements=["E-W", "W-E"]),
        ]
        result = gen.generate(phases=phases, cycle_time_sec=90)
        svg_string = result.svg
    """
    
    # Standard movement colors
    MOVEMENT_COLORS = {
        "N-S": "#2E86AB",  # Blue
        "S-N": "#2E86AB",
        "E-W": "#A23B72",  # Magenta
        "W-E": "#A23B72",
        "N-W": "#F18F01",  # Orange (left turns)
        "S-E": "#F18F01",
        "E-N": "#C73E1D",  # Red-orange
        "W-S": "#C73E1D",
        "N-E": "#3B7D4F",  # Green (right turns)
        "S-W": "#3B7D4F",
        "E-S": "#6B4984",  # Purple
        "W-N": "#6B4984",
    }
    
    # NEMA phase numbering
    NEMA_PHASES = {
        1: "NBL + SBT",   # Phase 1: Northbound Left + Southbound Through
        2: "NBT + SBT",   # Phase 2: North-South Through
        3: "EBL + WBT",   # Phase 3: Eastbound Left + Westbound Through
        4: "EBT + WBT",   # Phase 4: East-West Through
        5: "SBL + NBT",   # Phase 5: Southbound Left + Northbound Through
        6: "NBT + SBT",   # Phase 6: North-South Through
        7: "WBL + EBT",   # Phase 7: Westbound Left + Eastbound Through
        8: "EBT + WBT",   # Phase 8: East-West Through
    }
    
    def __init__(self):
        self.svg: SVGGenerator | None = None
        self.config: SignalConfig | None = None
    
    def generate(
        self,
        phases: list[dict | SignalPhase] | None = None,
        cycle_time_sec: int = 90,
        show_intersection_view: bool = True,
        record_primitives: bool = False,
        **kwargs,
    ) -> SignalResult:
        """
        Generate a signal timing diagram SVG.
        
        Args:
            phases: List of signal phases (dicts or SignalPhase objects)
            cycle_time_sec: Total cycle time in seconds
            show_intersection_view: Include intersection layout
            **kwargs: Additional configuration options
        
        Returns:
            SignalResult with SVG string and metadata
        """
        try:
            # Convert dict phases to SignalPhase objects
            if phases is None:
                phases = self._default_phases()
            else:
                phases = [
                    SignalPhase(**p) if isinstance(p, dict) else p
                    for p in phases
                ]
            
            # Validate phases
            total_duration = sum(p.duration_sec for p in phases)
            if total_duration > cycle_time_sec:
                return SignalResult(
                    success=False,
                    svg="",
                    config=SignalConfig(),
                    error=f"Total phase duration ({total_duration}s) exceeds cycle time ({cycle_time_sec}s)",
                )
            
            # Build configuration
            self.config = SignalConfig(
                phases=phases,
                cycle_time_sec=cycle_time_sec,
                show_intersection_view=show_intersection_view,
                **{k: v for k, v in kwargs.items() if hasattr(SignalConfig, k)},
            )
            
            # Initialize SVG
            self.svg = SVGGenerator(
                width=self.config.canvas_width,
                height=self.config.canvas_height,
                background="#F5F5F5",
                scale=self.config.scale,
                record_primitives=record_primitives,
            )
            
            # Draw components
            if self.config.show_timing_bar:
                self._draw_timing_bar()
            
            if self.config.show_phase_diagram:
                self._draw_phase_diagram()
            
            if self.config.show_intersection_view:
                self._draw_intersection_view()
            
            self._draw_legend()
            self._draw_annotations()
            
            # Render SVG
            svg_output = self.svg.render()
            primitives = list(getattr(self.svg, "primitives", []) or []) if record_primitives else []
             
            return SignalResult(
                success=True,
                svg=svg_output,
                config=self.config,
                metadata={
                    "type": "SIGNAL",
                    "cycle_time_sec": cycle_time_sec,
                    "phase_count": len(phases),
                    "total_green_time_sec": sum(p.green_time_sec for p in phases),
                    "effective_green_ratio": sum(p.green_time_sec for p in phases) / cycle_time_sec,
                    "movements": list(set(m for p in phases for m in p.movements)),
                    "primitives": primitives,
                },
            )
        
        except Exception as e:
            return SignalResult(
                success=False,
                svg="",
                config=self.config or SignalConfig(),
                error=str(e),
            )
    
    def _default_phases(self) -> list[SignalPhase]:
        """Create default 4-phase signal timing."""
        return [
            SignalPhase(
                name="Phase 1",
                duration_sec=30,
                movements=["N-S", "S-N"],
                pedestrian=True,
            ),
            SignalPhase(
                name="Phase 2",
                duration_sec=10,
                movements=["N-W", "S-E"],
                protected_left=True,
            ),
            SignalPhase(
                name="Phase 3",
                duration_sec=25,
                movements=["E-W", "W-E"],
                pedestrian=True,
            ),
            SignalPhase(
                name="Phase 4",
                duration_sec=10,
                movements=["E-N", "W-S"],
                protected_left=True,
            ),
        ]
    
    def _draw_timing_bar(self) -> None:
        """Draw horizontal timing bar showing green/yellow/red splits."""
        cfg = self.config
        
        self.svg.begin_group("timing_bar")
        
        # Bar dimensions
        bar_x = -200
        bar_y = 150
        bar_width = 400
        bar_height = 30
        
        # Background (represents full cycle)
        self.svg.add_rect(
            bar_x, bar_y,
            bar_width, bar_height,
            style=Style(fill="#333333", stroke="#111111", stroke_width=2),
        )
        
        # Draw each phase as colored segments
        current_x = bar_x
        pixels_per_sec = bar_width / cfg.cycle_time_sec
        
        for i, phase in enumerate(cfg.phases):
            # Green segment
            green_width = phase.green_time_sec * pixels_per_sec
            self.svg.add_rect(
                current_x, bar_y,
                green_width, bar_height,
                style=Style(fill="#00AA00", stroke="none"),
            )
            
            # Phase label
            self.svg.add_text(
                current_x + green_width / 2,
                bar_y + bar_height / 2,
                f"{phase.green_time_sec}s",
                Style(stroke="#FFFFFF", font_size=10),
            )
            
            current_x += green_width
            
            # Yellow segment
            yellow_width = phase.yellow_time_sec * pixels_per_sec
            self.svg.add_rect(
                current_x, bar_y,
                yellow_width, bar_height,
                style=Style(fill="#FFCC00", stroke="none"),
            )
            current_x += yellow_width
            
            # All-red segment
            red_width = phase.all_red_sec * pixels_per_sec
            self.svg.add_rect(
                current_x, bar_y,
                red_width, bar_height,
                style=Style(fill="#CC0000", stroke="none"),
            )
            current_x += red_width
        
        # Time scale below
        for sec in range(0, cfg.cycle_time_sec + 1, 15):
            x = bar_x + sec * pixels_per_sec
            self.svg.add_line(
                x, bar_y - 5,
                x, bar_y,
                style=Style(stroke="#333333", stroke_width=1),
            )
            self.svg.add_text(
                x, bar_y - 10,
                f"{sec}s",
                Style(stroke="#333333", font_size=8),
            )
        
        # Title
        self.svg.add_text(
            bar_x + bar_width / 2,
            bar_y + bar_height + 15,
            f"Cycle Time: {cfg.cycle_time_sec} seconds",
            Style(stroke="#333333", font_size=10),
        )
        
        self.svg.end_group()
    
    def _draw_phase_diagram(self) -> None:
        """Draw phase sequence diagram showing each phase's movements."""
        cfg = self.config
        
        self.svg.begin_group("phase_diagram")
        
        # Phase boxes
        box_width = 80
        box_height = 60
        start_x = -200
        start_y = 80
        gap = 20
        
        for i, phase in enumerate(cfg.phases):
            x = start_x + i * (box_width + gap)
            y = start_y
            
            # Phase box
            box_style = Style(
                fill="#FFFFFF",
                stroke="#333333",
                stroke_width=2,
            )
            
            if phase.protected_left:
                box_style.fill = "#FFF3CD"  # Light yellow for protected
            elif phase.pedestrian:
                box_style.fill = "#D4EDDA"  # Light green for pedestrian
            
            self.svg.add_rect(
                x, y,
                box_width, box_height,
                style=box_style,
                rx=5, ry=5,
            )
            
            # Phase name
            self.svg.add_text(
                x + box_width / 2,
                y + 15,
                phase.name,
                Style(stroke="#333333", font_size=10),
            )
            
            # Movements
            movements_text = ", ".join(phase.movements[:2])
            self.svg.add_text(
                x + box_width / 2,
                y + 30,
                movements_text,
                Style(stroke="#666666", font_size=8),
            )
            
            # Duration
            self.svg.add_text(
                x + box_width / 2,
                y + 45,
                f"{phase.duration_sec}s",
                Style(stroke="#00AA00", font_size=11),
            )
            
            # Protected left indicator
            if phase.protected_left:
                self.svg.add_text(
                    x + box_width - 10,
                    y + 10,
                    "⭮",
                    Style(stroke="#F18F01", font_size=10),
                )
            
            # Pedestrian indicator
            if phase.pedestrian:
                self.svg.add_text(
                    x + 10,
                    y + 10,
                    "🚶",
                    Style(stroke="#333333", font_size=8),
                )
            
            # Arrow to next phase
            if i < len(cfg.phases) - 1:
                arrow_x1 = x + box_width + 2
                arrow_x2 = arrow_x1 + gap - 4
                arrow_y = y + box_height / 2
                
                self.svg.add_arrow(
                    arrow_x1, arrow_y,
                    arrow_x2, arrow_y,
                    head_size=5,
                    style=Style(stroke="#666666", stroke_width=1.5),
                )
        
        # Wrap-around arrow (last to first)
        if len(cfg.phases) > 1:
            last_x = start_x + (len(cfg.phases) - 1) * (box_width + gap) + box_width + 10
            first_x = start_x - 10
            wrap_y = start_y + box_height + 15
            
            # Draw curved wrap-around
            self.svg.add_polyline(
                [
                    (last_x, start_y + box_height / 2),
                    (last_x + 15, start_y + box_height / 2),
                    (last_x + 15, wrap_y),
                    (first_x - 15, wrap_y),
                    (first_x - 15, start_y + box_height / 2),
                    (first_x, start_y + box_height / 2),
                ],
                style=Style(stroke="#666666", stroke_width=1.5, fill="none"),
            )
        
        self.svg.end_group()
    
    def _draw_intersection_view(self) -> None:
        """Draw top-down intersection view with signal movements."""
        cfg = self.config
        
        self.svg.begin_group("intersection_view")
        
        # Intersection center
        cx = 0
        cy = -80
        road_width = 30
        road_length = 60
        
        # Draw roads
        road_style = RoadStyles.PAVEMENT
        
        # North-South road
        self.svg.add_rect(
            cx - road_width / 2,
            cy - road_length,
            road_width,
            road_length * 2,
            style=road_style,
        )
        
        # East-West road
        self.svg.add_rect(
            cx - road_length,
            cy - road_width / 2,
            road_length * 2,
            road_width,
            style=road_style,
        )
        
        # Intersection box
        self.svg.add_rect(
            cx - road_width / 2,
            cy - road_width / 2,
            road_width,
            road_width,
            style=Style(fill="#555555", stroke="none"),
        )
        
        # Lane markings
        marking_style = RoadStyles.LANE_LINE
        
        # N-S center line
        self.svg.add_line(
            cx, cy - road_length,
            cx, cy - road_width / 2 - 5,
            style=RoadStyles.CENTER_LINE,
        )
        self.svg.add_line(
            cx, cy + road_width / 2 + 5,
            cx, cy + road_length,
            style=RoadStyles.CENTER_LINE,
        )
        
        # E-W center line
        self.svg.add_line(
            cx - road_length, cy,
            cx - road_width / 2 - 5, cy,
            style=RoadStyles.CENTER_LINE,
        )
        self.svg.add_line(
            cx + road_width / 2 + 5, cy,
            cx + road_length, cy,
            style=RoadStyles.CENTER_LINE,
        )
        
        # Stop lines
        stop_style = RoadStyles.STOP_LINE
        stop_offset = road_width / 2 + 2
        
        # North approach stop line
        self.svg.add_line(
            cx - road_width / 2 + 2, cy - stop_offset,
            cx, cy - stop_offset,
            style=stop_style,
        )
        
        # South approach stop line
        self.svg.add_line(
            cx, cy + stop_offset,
            cx + road_width / 2 - 2, cy + stop_offset,
            style=stop_style,
        )
        
        # East approach stop line
        self.svg.add_line(
            cx + stop_offset, cy - road_width / 2 + 2,
            cx + stop_offset, cy,
            style=stop_style,
        )
        
        # West approach stop line
        self.svg.add_line(
            cx - stop_offset, cy,
            cx - stop_offset, cy + road_width / 2 - 2,
            style=stop_style,
        )
        
        # Direction labels
        label_offset = road_length + 10
        self.svg.add_text(cx, cy - label_offset, "N", Style(stroke="#333333", font_size=12))
        self.svg.add_text(cx, cy + label_offset, "S", Style(stroke="#333333", font_size=12))
        self.svg.add_text(cx + label_offset, cy, "E", Style(stroke="#333333", font_size=12))
        self.svg.add_text(cx - label_offset, cy, "W", Style(stroke="#333333", font_size=12))
        
        # Signal heads
        if cfg.show_movement_arrows:
            self._draw_signal_movements(cx, cy, road_width)
        
        self.svg.end_group()
    
    def _draw_signal_movements(self, cx: float, cy: float, road_width: float) -> None:
        """Draw movement arrows at intersection."""
        cfg = self.config
        
        # Collect all movements from phases
        all_movements = set()
        for phase in cfg.phases:
            all_movements.update(phase.movements)
        
        # Movement arrow definitions
        arrow_offset = road_width / 2 + 15
        arrow_length = 15
        
        movement_arrows = {
            "N-S": (cx + 5, cy + arrow_offset, cx + 5, cy + arrow_offset + arrow_length),
            "S-N": (cx - 5, cy - arrow_offset, cx - 5, cy - arrow_offset - arrow_length),
            "E-W": (cx - arrow_offset, cy + 5, cx - arrow_offset - arrow_length, cy + 5),
            "W-E": (cx + arrow_offset, cy - 5, cx + arrow_offset + arrow_length, cy - 5),
            "N-W": (cx - 3, cy + arrow_offset, cx - arrow_offset, cy + 3),
            "S-E": (cx + 3, cy - arrow_offset, cx + arrow_offset, cy - 3),
            "E-N": (cx + arrow_offset, cy + 3, cx + 3, cy - arrow_offset),
            "W-S": (cx - arrow_offset, cy - 3, cx - 3, cy + arrow_offset),
        }
        
        for movement in all_movements:
            if movement in movement_arrows:
                x1, y1, x2, y2 = movement_arrows[movement]
                color = self.MOVEMENT_COLORS.get(movement, "#666666")
                
                self.svg.add_arrow(
                    x1, y1, x2, y2,
                    head_size=5,
                    style=Style(stroke=color, stroke_width=2),
                )
    
    def _draw_legend(self) -> None:
        """Draw color legend for phases."""
        cfg = self.config
        
        self.svg.begin_group("legend")
        
        legend_x = 150
        legend_y = -100
        item_height = 18
        
        # Title
        self.svg.add_text(
            legend_x, legend_y,
            "Legend",
            Style(stroke="#333333", font_size=11),
        )
        
        # Green/Yellow/Red
        colors = [
            ("#00AA00", "Green"),
            ("#FFCC00", "Yellow"),
            ("#CC0000", "All Red"),
        ]
        
        for i, (color, label) in enumerate(colors):
            y = legend_y - (i + 1) * item_height
            
            self.svg.add_rect(
                legend_x - 40, y - 5,
                15, 10,
                style=Style(fill=color, stroke="#333333", stroke_width=1),
            )
            self.svg.add_text(
                legend_x, y,
                label,
                Style(stroke="#333333", font_size=9),
            )
        
        # Phase types
        phase_types = [
            ("#D4EDDA", "Pedestrian Phase"),
            ("#FFF3CD", "Protected Left"),
        ]
        
        for i, (color, label) in enumerate(phase_types):
            y = legend_y - (len(colors) + i + 1) * item_height
            
            self.svg.add_rect(
                legend_x - 40, y - 5,
                15, 10,
                style=Style(fill=color, stroke="#333333", stroke_width=1),
            )
            self.svg.add_text(
                legend_x, y,
                label,
                Style(stroke="#333333", font_size=9),
            )
        
        self.svg.end_group()
    
    def _draw_annotations(self) -> None:
        """Draw title and summary annotations."""
        cfg = self.config
        
        self.svg.begin_group("annotations")
        
        # Title
        self.svg.add_text(
            0, 200,
            "SIGNAL TIMING DIAGRAM",
            Style(stroke="#333333", font_size=14),
        )
        
        # Summary statistics
        total_green = sum(p.green_time_sec for p in cfg.phases)
        efficiency = total_green / cfg.cycle_time_sec * 100
        
        self.svg.add_text(
            0, 185,
            f"Total Green: {total_green}s | Efficiency: {efficiency:.1f}%",
            Style(stroke="#666666", font_size=10),
        )
        
        # Phase summary
        phase_summary = " → ".join([p.name for p in cfg.phases])
        self.svg.add_text(
            0, 55,
            f"Sequence: {phase_summary}",
            Style(stroke="#666666", font_size=9),
        )
        
        self.svg.end_group()
