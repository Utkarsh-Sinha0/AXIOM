"""
AXIOM Urban V2.0 - SVG Generator Base

Base class for parametric SVG generation.
Provides primitives for creating road geometry visualizations.
"""

import math
from dataclasses import dataclass, field
from typing import Any
from xml.etree import ElementTree as ET


@dataclass
class Point:
    """2D point with optional metadata."""
    x: float
    y: float
    metadata: dict[str, Any] = field(default_factory=dict)
    
    def __iter__(self):
        return iter((self.x, self.y))
    
    def distance_to(self, other: "Point") -> float:
        """Calculate Euclidean distance to another point."""
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)
    
    def rotate(self, angle_deg: float, origin: "Point | None" = None) -> "Point":
        """Rotate point around origin by given angle in degrees."""
        origin = origin or Point(0, 0)
        angle_rad = math.radians(angle_deg)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        
        # Translate to origin
        dx = self.x - origin.x
        dy = self.y - origin.y
        
        # Rotate
        new_x = dx * cos_a - dy * sin_a
        new_y = dx * sin_a + dy * cos_a
        
        # Translate back
        return Point(new_x + origin.x, new_y + origin.y, self.metadata.copy())
    
    def translate(self, dx: float, dy: float) -> "Point":
        """Translate point by given offset."""
        return Point(self.x + dx, self.y + dy, self.metadata.copy())
    
    def scale(self, factor: float, origin: "Point | None" = None) -> "Point":
        """Scale point relative to origin."""
        origin = origin or Point(0, 0)
        dx = (self.x - origin.x) * factor
        dy = (self.y - origin.y) * factor
        return Point(origin.x + dx, origin.y + dy, self.metadata.copy())


@dataclass
class Style:
    """SVG styling attributes."""
    stroke: str = "black"
    stroke_width: float = 1.0
    fill: str = "none"
    stroke_linecap: str = "round"
    stroke_linejoin: str = "round"
    stroke_dasharray: str | None = None
    opacity: float = 1.0
    font_size: int = 12
    font_family: str = "Arial, sans-serif"
    text_anchor: str = "middle"
    
    def to_dict(self) -> dict[str, str]:
        """Convert to SVG attribute dictionary."""
        attrs = {
            "stroke": self.stroke,
            "stroke-width": str(self.stroke_width),
            "fill": self.fill,
            "stroke-linecap": self.stroke_linecap,
            "stroke-linejoin": self.stroke_linejoin,
            "opacity": str(self.opacity),
        }
        if self.stroke_dasharray:
            attrs["stroke-dasharray"] = self.stroke_dasharray
        return attrs
    
    def to_text_dict(self) -> dict[str, str]:
        """Convert to SVG text attribute dictionary."""
        return {
            "font-size": str(self.font_size),
            "font-family": self.font_family,
            "text-anchor": self.text_anchor,
            "fill": self.stroke,  # Use stroke color for text
        }


# Predefined styles for road elements
class RoadStyles:
    """Standard road geometry styles."""
    
    # Road surfaces
    PAVEMENT = Style(stroke="#4a4a4a", stroke_width=0, fill="#666666")
    ASPHALT = Style(stroke="#333333", stroke_width=0, fill="#444444")
    
    # Lane markings
    CENTER_LINE = Style(stroke="#FFD700", stroke_width=2, fill="none")  # Yellow
    LANE_LINE = Style(stroke="#FFFFFF", stroke_width=1.5, fill="none", stroke_dasharray="10,5")
    EDGE_LINE = Style(stroke="#FFFFFF", stroke_width=2, fill="none")
    STOP_LINE = Style(stroke="#FFFFFF", stroke_width=4, fill="none")
    CROSSWALK = Style(stroke="#FFFFFF", stroke_width=3, fill="none", stroke_dasharray="20,10")
    
    # Special markings
    ARROW = Style(stroke="none", stroke_width=0, fill="#FFFFFF")
    ISLAND = Style(stroke="#888888", stroke_width=1, fill="#99CC99")  # Green island
    MEDIAN = Style(stroke="#666666", stroke_width=1, fill="#777777")
    
    # Signals
    SIGNAL_RED = Style(stroke="#222222", stroke_width=2, fill="#FF0000")
    SIGNAL_YELLOW = Style(stroke="#222222", stroke_width=2, fill="#FFFF00")
    SIGNAL_GREEN = Style(stroke="#222222", stroke_width=2, fill="#00FF00")
    
    # Annotations
    DIMENSION = Style(stroke="#0066CC", stroke_width=0.5, fill="none")
    LABEL = Style(stroke="#000000", font_size=10)


class SVGGenerator:
    """
    Base class for parametric SVG generation.
    
    Provides methods for drawing common road geometry elements:
    - Lines, arcs, circles
    - Polygons, rectangles
    - Text labels
    - Arrows and markers
    
    All coordinates use a Cartesian system with origin at center.
    Y-axis points up (standard math convention).
    
    Usage:
        svg = SVGGenerator(width=800, height=600)
        svg.add_line(0, 0, 100, 100, stroke="black")
        svg.add_circle(50, 50, r=10, fill="red")
        output = svg.render()
    """
    
    def __init__(
        self,
        width: int = 800,
        height: int = 600,
        background: str = "#E8E8E8",
        margin: int = 50,
        scale: float = 1.0,
        record_primitives: bool = False,
    ):
        """
        Initialize SVG generator.
        
        Args:
            width: Canvas width in pixels
            height: Canvas height in pixels
            background: Background color
            margin: Margin around content
            scale: Scale factor for coordinates (pixels per meter)
        """
        self.width = width
        self.height = height
        self.background = background
        self.margin = margin
        self.scale = scale
        self.record_primitives = bool(record_primitives)
        self.primitives: list[dict[str, Any]] = []
        
        # SVG elements list (order matters for layering)
        self._elements: list[ET.Element] = []
        
        # Defs for reusable elements (markers, gradients, etc.)
        self._defs: list[ET.Element] = []
        
        # Groups for organizing elements
        self._groups: dict[str, list[ET.Element]] = {}
        
        # Current group context
        self._current_group: str | None = None

    def _record(self, primitive: dict[str, Any]) -> None:
        if not self.record_primitives:
            return
        # Keep the recorder payload JSON-serializable.
        self.primitives.append(primitive)
    
    def _to_svg_coords(self, x: float, y: float) -> tuple[float, float]:
        """
        Convert Cartesian coordinates to SVG coordinates.
        
        SVG has origin at top-left with Y pointing down.
        We use origin at center with Y pointing up.
        """
        svg_x = self.width / 2 + x * self.scale
        svg_y = self.height / 2 - y * self.scale  # Flip Y axis
        return svg_x, svg_y
    
    def _add_element(self, element: ET.Element) -> None:
        """Add element to current context."""
        if self._current_group:
            if self._current_group not in self._groups:
                self._groups[self._current_group] = []
            self._groups[self._current_group].append(element)
        else:
            self._elements.append(element)
    
    def begin_group(self, group_id: str, transform: str | None = None) -> None:
        """Begin a named group for organizing elements."""
        self._current_group = group_id
        if group_id not in self._groups:
            self._groups[group_id] = []
    
    def end_group(self) -> None:
        """End current group context."""
        self._current_group = None
    
    def add_def(self, element: ET.Element) -> None:
        """Add element to defs section."""
        self._defs.append(element)
    
    def add_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        style: Style | None = None,
        layer: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add a line element.
        
        Args:
            x1, y1: Start point
            x2, y2: End point
            style: Style object or None for defaults
            **kwargs: Additional SVG attributes
        """
        svg_x1, svg_y1 = self._to_svg_coords(x1, y1)
        svg_x2, svg_y2 = self._to_svg_coords(x2, y2)
        
        attrs = {
            "x1": f"{svg_x1:.2f}",
            "y1": f"{svg_y1:.2f}",
            "x2": f"{svg_x2:.2f}",
            "y2": f"{svg_y2:.2f}",
        }
        
        if style:
            attrs.update(style.to_dict())
        else:
            attrs.update({"stroke": "black", "stroke-width": "1"})
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        element = ET.Element("line", attrs)
        self._add_element(element)
        self._record(
            {
                "type": "line",
                "layer": layer,
                "x1": float(x1),
                "y1": float(y1),
                "x2": float(x2),
                "y2": float(y2),
            }
        )
    
    def add_polyline(
        self,
        points: list[tuple[float, float]] | list[Point],
        style: Style | None = None,
        closed: bool = False,
        layer: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add a polyline or polygon element.
        
        Args:
            points: List of (x, y) tuples or Point objects
            style: Style object
            closed: If True, creates a polygon instead of polyline
            **kwargs: Additional SVG attributes
        """
        svg_points = []
        for p in points:
            if isinstance(p, Point):
                x, y = p.x, p.y
            else:
                x, y = p
            svg_x, svg_y = self._to_svg_coords(x, y)
            svg_points.append(f"{svg_x:.2f},{svg_y:.2f}")
        
        attrs = {"points": " ".join(svg_points)}
        
        if style:
            attrs.update(style.to_dict())
        else:
            attrs.update({"stroke": "black", "stroke-width": "1", "fill": "none"})
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        tag = "polygon" if closed else "polyline"
        element = ET.Element(tag, attrs)
        self._add_element(element)
        pts: list[tuple[float, float]] = []
        for p in points:
            if isinstance(p, Point):
                pts.append((float(p.x), float(p.y)))
            else:
                x, y = p
                pts.append((float(x), float(y)))
        self._record(
            {
                "type": "polyline",
                "layer": layer,
                "closed": bool(closed),
                "points": pts,
            }
        )
    
    def add_circle(
        self,
        cx: float,
        cy: float,
        r: float,
        style: Style | None = None,
        layer: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add a circle element.
        
        Args:
            cx, cy: Center coordinates
            r: Radius
            style: Style object
            **kwargs: Additional SVG attributes
        """
        svg_cx, svg_cy = self._to_svg_coords(cx, cy)
        
        attrs = {
            "cx": f"{svg_cx:.2f}",
            "cy": f"{svg_cy:.2f}",
            "r": f"{r * self.scale:.2f}",
        }
        
        if style:
            attrs.update(style.to_dict())
        else:
            attrs.update({"stroke": "black", "stroke-width": "1", "fill": "none"})
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        element = ET.Element("circle", attrs)
        self._add_element(element)
        self._record(
            {
                "type": "circle",
                "layer": layer,
                "cx": float(cx),
                "cy": float(cy),
                "r": float(r),
            }
        )
    
    def add_arc(
        self,
        cx: float,
        cy: float,
        r: float,
        start_angle: float,
        end_angle: float,
        style: Style | None = None,
        layer: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add an arc element using SVG path.
        
        Args:
            cx, cy: Center coordinates
            r: Radius
            start_angle: Start angle in degrees (0 = right, 90 = up)
            end_angle: End angle in degrees
            style: Style object
            **kwargs: Additional SVG attributes
        """
        # Calculate start and end points
        start_rad = math.radians(start_angle)
        end_rad = math.radians(end_angle)
        
        x1 = cx + r * math.cos(start_rad)
        y1 = cy + r * math.sin(start_rad)
        x2 = cx + r * math.cos(end_rad)
        y2 = cy + r * math.sin(end_rad)
        
        svg_x1, svg_y1 = self._to_svg_coords(x1, y1)
        svg_x2, svg_y2 = self._to_svg_coords(x2, y2)
        scaled_r = r * self.scale
        
        # Determine large arc and sweep flags
        angle_diff = (end_angle - start_angle) % 360
        large_arc = 1 if angle_diff > 180 else 0
        sweep = 0  # Counter-clockwise in SVG coordinates (because Y is flipped)
        
        d = f"M {svg_x1:.2f},{svg_y1:.2f} A {scaled_r:.2f},{scaled_r:.2f} 0 {large_arc},{sweep} {svg_x2:.2f},{svg_y2:.2f}"
        
        attrs = {"d": d}
        
        if style:
            attrs.update(style.to_dict())
        else:
            attrs.update({"stroke": "black", "stroke-width": "1", "fill": "none"})
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        element = ET.Element("path", attrs)
        self._add_element(element)
        self._record(
            {
                "type": "arc",
                "layer": layer,
                "cx": float(cx),
                "cy": float(cy),
                "r": float(r),
                "start_angle": float(start_angle),
                "end_angle": float(end_angle),
            }
        )
    
    def add_rect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        style: Style | None = None,
        rx: float = 0,
        ry: float = 0,
        layer: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add a rectangle element.
        
        Args:
            x, y: Top-left corner (in Cartesian coords)
            width, height: Dimensions
            style: Style object
            rx, ry: Corner radii for rounded rectangles
            **kwargs: Additional SVG attributes
        """
        # Convert top-left to center-based coords
        svg_x, svg_y = self._to_svg_coords(x, y + height)  # Top-left in SVG
        
        attrs = {
            "x": f"{svg_x:.2f}",
            "y": f"{svg_y:.2f}",
            "width": f"{width * self.scale:.2f}",
            "height": f"{height * self.scale:.2f}",
        }
        
        if rx > 0:
            attrs["rx"] = f"{rx * self.scale:.2f}"
        if ry > 0:
            attrs["ry"] = f"{ry * self.scale:.2f}"
        
        if style:
            attrs.update(style.to_dict())
        else:
            attrs.update({"stroke": "black", "stroke-width": "1", "fill": "none"})
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        element = ET.Element("rect", attrs)
        self._add_element(element)
        self._record(
            {
                "type": "rect",
                "layer": layer,
                "x": float(x),
                "y": float(y),
                "width": float(width),
                "height": float(height),
                "rx": float(rx),
                "ry": float(ry),
            }
        )
    
    def add_path(
        self,
        d: str,
        style: Style | None = None,
        transform: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add a path element with raw path data.
        
        Note: Path data should use SVG coordinates directly.
        
        Args:
            d: SVG path data string
            style: Style object
            transform: SVG transform string
            **kwargs: Additional SVG attributes
        """
        attrs = {"d": d}
        
        if transform:
            attrs["transform"] = transform
        
        if style:
            attrs.update(style.to_dict())
        else:
            attrs.update({"stroke": "black", "stroke-width": "1", "fill": "none"})
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        element = ET.Element("path", attrs)
        self._add_element(element)
    
    def add_text(
        self,
        x: float,
        y: float,
        text: str,
        style: Style | None = None,
        rotation: float = 0,
        layer: str | None = None,
        **kwargs,
    ) -> None:
        """
        Add a text element.
        
        Args:
            x, y: Position
            text: Text content
            style: Style object
            rotation: Rotation angle in degrees
            **kwargs: Additional SVG attributes
        """
        svg_x, svg_y = self._to_svg_coords(x, y)
        
        attrs = {
            "x": f"{svg_x:.2f}",
            "y": f"{svg_y:.2f}",
        }
        
        if rotation != 0:
            attrs["transform"] = f"rotate({rotation},{svg_x:.2f},{svg_y:.2f})"
        
        if style:
            attrs.update(style.to_text_dict())
        else:
            attrs.update({
                "font-size": "12",
                "font-family": "Arial, sans-serif",
                "text-anchor": "middle",
                "fill": "black",
            })
        
        attrs.update({k.replace("_", "-"): str(v) for k, v in kwargs.items()})
        
        element = ET.Element("text", attrs)
        element.text = text
        self._add_element(element)
        self._record(
            {
                "type": "text",
                "layer": layer,
                "x": float(x),
                "y": float(y),
                "text": str(text),
                "rotation": float(rotation or 0.0),
            }
        )
    
    def add_arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        head_size: float = 10,
        style: Style | None = None,
        **kwargs,
    ) -> None:
        """
        Add an arrow with arrowhead.
        
        Args:
            x1, y1: Start point
            x2, y2: End point
            head_size: Size of arrowhead
            style: Style object
            **kwargs: Additional SVG attributes
        """
        # Draw line
        self.add_line(x1, y1, x2, y2, style, **kwargs)
        
        # Calculate arrowhead
        angle = math.atan2(y2 - y1, x2 - x1)
        head_angle = math.radians(30)  # 30 degree arrowhead
        
        # Arrowhead points
        ax1 = x2 - head_size * math.cos(angle - head_angle) / self.scale
        ay1 = y2 - head_size * math.sin(angle - head_angle) / self.scale
        ax2 = x2 - head_size * math.cos(angle + head_angle) / self.scale
        ay2 = y2 - head_size * math.sin(angle + head_angle) / self.scale
        
        arrow_style = style or RoadStyles.ARROW
        self.add_polyline(
            [(ax1, ay1), (x2, y2), (ax2, ay2)],
            style=Style(
                stroke=arrow_style.stroke if arrow_style.stroke != "none" else "black",
                stroke_width=arrow_style.stroke_width or 1.5,
                fill="none",
            ),
        )
    
    def add_road_lane(
        self,
        points: list[tuple[float, float]],
        lane_width: float = 3.5,
        style: Style | None = None,
    ) -> None:
        """
        Add a road lane with proper width.
        
        Args:
            points: Centerline points
            lane_width: Lane width in meters
            style: Style for lane surface
        """
        if len(points) < 2:
            return
        
        # Create offset polygon for lane width
        left_points = []
        right_points = []
        
        for i, (x, y) in enumerate(points):
            if i == 0:
                # First point - use direction to next point
                dx = points[1][0] - x
                dy = points[1][1] - y
            elif i == len(points) - 1:
                # Last point - use direction from previous point
                dx = x - points[i-1][0]
                dy = y - points[i-1][1]
            else:
                # Middle point - average directions
                dx1 = x - points[i-1][0]
                dy1 = y - points[i-1][1]
                dx2 = points[i+1][0] - x
                dy2 = points[i+1][1] - y
                dx = dx1 + dx2
                dy = dy1 + dy2
            
            # Normalize and perpendicular
            length = math.sqrt(dx * dx + dy * dy)
            if length > 0:
                nx = -dy / length * (lane_width / 2)
                ny = dx / length * (lane_width / 2)
                left_points.append((x + nx, y + ny))
                right_points.append((x - nx, y - ny))
        
        # Create closed polygon
        polygon_points = left_points + list(reversed(right_points))
        self.add_polyline(polygon_points, style or RoadStyles.PAVEMENT, closed=True)
    
    def add_dimension(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        label: str,
        offset: float = 10,
    ) -> None:
        """
        Add a dimension annotation.
        
        Args:
            x1, y1: Start point
            x2, y2: End point
            label: Dimension text
            offset: Offset from line
        """
        # Calculate direction
        dx = x2 - x1
        dy = y2 - y1
        length = math.sqrt(dx * dx + dy * dy)
        
        if length == 0:
            return
        
        # Perpendicular offset
        nx = -dy / length * offset
        ny = dx / length * offset
        
        # Offset points
        ox1, oy1 = x1 + nx, y1 + ny
        ox2, oy2 = x2 + nx, y2 + ny
        
        # Draw dimension line
        self.add_line(ox1, oy1, ox2, oy2, RoadStyles.DIMENSION)
        
        # Draw extension lines
        self.add_line(x1, y1, ox1, oy1, RoadStyles.DIMENSION)
        self.add_line(x2, y2, ox2, oy2, RoadStyles.DIMENSION)
        
        # Draw end markers
        marker_size = 3
        self.add_line(ox1 - marker_size, oy1, ox1 + marker_size, oy1, RoadStyles.DIMENSION)
        self.add_line(ox2 - marker_size, oy2, ox2 + marker_size, oy2, RoadStyles.DIMENSION)
        
        # Add label at midpoint
        mid_x = (ox1 + ox2) / 2
        mid_y = (oy1 + oy2) / 2
        rotation = math.degrees(math.atan2(dy, dx))
        
        self.add_text(mid_x, mid_y + 3, label, RoadStyles.LABEL, rotation=rotation)
    
    def add_compass(self, x: float, y: float, size: float = 30) -> None:
        """
        Add a north arrow compass.
        
        Args:
            x, y: Position
            size: Size of compass
        """
        # North arrow
        self.add_arrow(x, y, x, y + size / self.scale)
        self.add_text(x, y + size / self.scale + 5, "N", RoadStyles.LABEL)
    
    def add_scale_bar(self, x: float, y: float, length_m: float = 100) -> None:
        """
        Add a scale bar.
        
        Args:
            x, y: Position
            length_m: Length in meters
        """
        bar_length = length_m  # In coordinate units
        
        # Draw bar
        self.add_rect(x, y, bar_length, 3, Style(fill="#333333", stroke="none"))
        
        # Add label
        self.add_text(x + bar_length / 2, y - 5, f"{int(length_m)}m", RoadStyles.LABEL)
    
    def render(self) -> str:
        """
        Render the complete SVG as a string.
        
        Returns:
            SVG XML string
        """
        # Create root SVG element
        root = ET.Element("svg", {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": str(self.width),
            "height": str(self.height),
            "viewBox": f"0 0 {self.width} {self.height}",
        })
        
        # Add background
        bg = ET.SubElement(root, "rect", {
            "width": str(self.width),
            "height": str(self.height),
            "fill": self.background,
        })
        
        # Add defs section
        if self._defs:
            defs = ET.SubElement(root, "defs")
            for def_elem in self._defs:
                defs.append(def_elem)
        
        # Add ungrouped elements
        for elem in self._elements:
            root.append(elem)
        
        # Add grouped elements
        for group_id, elements in self._groups.items():
            group = ET.SubElement(root, "g", {"id": group_id})
            for elem in elements:
                group.append(elem)
        
        # Render to string
        return ET.tostring(root, encoding="unicode", method="xml")
    
    def save(self, filepath: str) -> None:
        """
        Save SVG to file.
        
        Args:
            filepath: Output file path
        """
        svg_content = self.render()
        with open(filepath, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write(svg_content)
    
    def clear(self) -> None:
        """Clear all elements."""
        self._elements.clear()
        self._defs.clear()
        self._groups.clear()
        self._current_group = None
