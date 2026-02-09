"""
Tests for SVG Generator Base.
"""

import pytest
from app.application.services.svg_generator import (
    SVGGenerator,
    Style,
    Point,
    RoadStyles,
)


class TestPoint:
    """Test Point class."""
    
    def test_point_creation(self):
        """Test creating a point."""
        p = Point(10, 20)
        assert p.x == 10
        assert p.y == 20
    
    def test_point_distance(self):
        """Test distance calculation."""
        p1 = Point(0, 0)
        p2 = Point(3, 4)
        assert p1.distance_to(p2) == 5.0
    
    def test_point_rotation(self):
        """Test point rotation."""
        p = Point(1, 0)
        rotated = p.rotate(90)
        assert abs(rotated.x) < 0.001
        assert abs(rotated.y - 1) < 0.001
    
    def test_point_translation(self):
        """Test point translation."""
        p = Point(10, 20)
        translated = p.translate(5, -5)
        assert translated.x == 15
        assert translated.y == 15
    
    def test_point_iteration(self):
        """Test point can be unpacked."""
        p = Point(10, 20)
        x, y = p
        assert x == 10
        assert y == 20


class TestStyle:
    """Test Style class."""
    
    def test_style_defaults(self):
        """Test default style values."""
        style = Style()
        assert style.stroke == "black"
        assert style.fill == "none"
    
    def test_style_to_dict(self):
        """Test converting style to SVG attributes."""
        style = Style(stroke="red", stroke_width=2, fill="blue")
        attrs = style.to_dict()
        
        assert attrs["stroke"] == "red"
        assert attrs["stroke-width"] == "2"
        assert attrs["fill"] == "blue"
    
    def test_style_text_attrs(self):
        """Test text style attributes."""
        style = Style(font_size=14, font_family="Arial")
        attrs = style.to_text_dict()
        
        assert attrs["font-size"] == "14"
        assert attrs["font-family"] == "Arial"


class TestSVGGenerator:
    """Test SVGGenerator base class."""
    
    def test_svg_creation(self):
        """Test creating an SVG generator."""
        svg = SVGGenerator(width=800, height=600)
        assert svg.width == 800
        assert svg.height == 600
    
    def test_add_line(self):
        """Test adding a line."""
        svg = SVGGenerator()
        svg.add_line(0, 0, 100, 100)
        
        output = svg.render()
        assert "<svg" in output
        assert "</svg>" in output
        assert "line" in output
    
    def test_add_circle(self):
        """Test adding a circle."""
        svg = SVGGenerator()
        svg.add_circle(50, 50, 10)
        
        output = svg.render()
        assert "circle" in output
    
    def test_add_rectangle(self):
        """Test adding a rectangle."""
        svg = SVGGenerator()
        svg.add_rect(0, 0, 100, 50)
        
        output = svg.render()
        assert "rect" in output
    
    def test_add_polyline(self):
        """Test adding a polyline."""
        svg = SVGGenerator()
        svg.add_polyline([(0, 0), (50, 50), (100, 0)])
        
        output = svg.render()
        assert "polyline" in output
    
    def test_add_polygon(self):
        """Test adding a polygon."""
        svg = SVGGenerator()
        svg.add_polyline([(0, 0), (50, 50), (100, 0)], closed=True)
        
        output = svg.render()
        assert "polygon" in output
    
    def test_add_text(self):
        """Test adding text."""
        svg = SVGGenerator()
        svg.add_text(50, 50, "Hello")
        
        output = svg.render()
        assert "text" in output
        assert "Hello" in output
    
    def test_add_arc(self):
        """Test adding an arc."""
        svg = SVGGenerator()
        svg.add_arc(0, 0, 50, 0, 90)
        
        output = svg.render()
        assert "path" in output
    
    def test_groups(self):
        """Test grouping elements."""
        svg = SVGGenerator()
        
        svg.begin_group("test_group")
        svg.add_line(0, 0, 100, 100)
        svg.end_group()
        
        output = svg.render()
        assert 'id="test_group"' in output
    
    def test_styles_applied(self):
        """Test that styles are applied."""
        svg = SVGGenerator()
        svg.add_line(0, 0, 100, 100, style=RoadStyles.CENTER_LINE)
        
        output = svg.render()
        assert "#FFD700" in output  # Yellow color
    
    def test_render_valid_svg(self):
        """Test that output is valid SVG."""
        svg = SVGGenerator()
        svg.add_circle(0, 0, 10)
        
        output = svg.render()
        
        assert output.startswith("<svg")
        assert output.endswith("</svg>")
        assert 'xmlns="http://www.w3.org/2000/svg"' in output
    
    def test_coordinate_transformation(self):
        """Test Cartesian to SVG coordinate transformation."""
        svg = SVGGenerator(width=800, height=600)
        
        # Center should map to center
        sx, sy = svg._to_svg_coords(0, 0)
        assert sx == 400  # width/2
        assert sy == 300  # height/2
    
    def test_clear(self):
        """Test clearing all elements."""
        svg = SVGGenerator()
        svg.add_line(0, 0, 100, 100)
        svg.clear()
        
        output = svg.render()
        assert "line" not in output


class TestRoadStyles:
    """Test predefined road styles."""
    
    def test_pavement_style(self):
        """Test pavement style exists."""
        assert RoadStyles.PAVEMENT.fill == "#666666"
    
    def test_lane_line_style(self):
        """Test lane line is dashed."""
        assert RoadStyles.LANE_LINE.stroke_dasharray is not None
    
    def test_center_line_is_yellow(self):
        """Test center line is yellow."""
        assert "FF" in RoadStyles.CENTER_LINE.stroke  # Contains yellow
    
    def test_signal_colors(self):
        """Test signal colors exist."""
        assert RoadStyles.SIGNAL_RED.fill == "#FF0000"
        assert RoadStyles.SIGNAL_GREEN.fill == "#00FF00"

