"""
Tests for CSV Parser Service

Sprint 2 Task S2-T2: Verify CSV parsing with column auto-detection.
"""

import pytest
import tempfile
from pathlib import Path

from app.application.services.parsers.csv_parser import (
    CSVParser,
    ColumnType,
    CSVParseResult,
)


class TestColumnTypeDetection:
    """Tests for column type detection."""

    def test_detect_location_columns(self):
        """Location-related columns should be detected."""
        parser = CSVParser()
        assert parser.detect_column_type("location") == ColumnType.LOCATION
        assert parser.detect_column_type("Junction Name") == ColumnType.LOCATION
        assert parser.detect_column_type("road_name") == ColumnType.LOCATION
        assert parser.detect_column_type("Site") == ColumnType.LOCATION

    def test_detect_coordinate_columns(self):
        """Coordinate columns should be detected."""
        parser = CSVParser()
        assert parser.detect_column_type("latitude") == ColumnType.LATITUDE
        assert parser.detect_column_type("lat") == ColumnType.LATITUDE
        assert parser.detect_column_type("longitude") == ColumnType.LONGITUDE
        assert parser.detect_column_type("lon") == ColumnType.LONGITUDE

    def test_detect_volume_columns(self):
        """Traffic volume columns should be detected."""
        parser = CSVParser()
        assert parser.detect_column_type("volume") == ColumnType.VOLUME
        assert parser.detect_column_type("vehicle_count") == ColumnType.VOLUME
        assert parser.detect_column_type("AADT") == ColumnType.VOLUME
        assert parser.detect_column_type("traffic_flow") == ColumnType.VOLUME

    def test_detect_speed_columns(self):
        """Speed columns should be detected."""
        parser = CSVParser()
        assert parser.detect_column_type("speed") == ColumnType.SPEED
        assert parser.detect_column_type("avg_speed") == ColumnType.SPEED
        assert parser.detect_column_type("velocity_kmph") == ColumnType.SPEED

    def test_detect_date_columns(self):
        """Date columns should be detected."""
        parser = CSVParser()
        assert parser.detect_column_type("date") == ColumnType.DATE
        assert parser.detect_column_type("observation_date") == ColumnType.DATE
        assert parser.detect_column_type("survey_date") == ColumnType.DATE

    def test_unknown_columns(self):
        """Unknown columns should return UNKNOWN type."""
        parser = CSVParser()
        assert parser.detect_column_type("random_field") == ColumnType.UNKNOWN
        assert parser.detect_column_type("xyz") == ColumnType.UNKNOWN


class TestDelimiterDetection:
    """Tests for delimiter detection."""

    def test_detect_comma_delimiter(self):
        """Should detect comma delimiter."""
        parser = CSVParser()
        sample = "col1,col2,col3\nval1,val2,val3"
        assert parser.detect_delimiter(sample) == ","

    def test_detect_semicolon_delimiter(self):
        """Should detect semicolon delimiter."""
        parser = CSVParser()
        sample = "col1;col2;col3\nval1;val2;val3"
        assert parser.detect_delimiter(sample) == ";"

    def test_detect_tab_delimiter(self):
        """Should detect tab delimiter."""
        parser = CSVParser()
        sample = "col1\tcol2\tcol3\nval1\tval2\tval3"
        assert parser.detect_delimiter(sample) == "\t"


class TestCSVParsing:
    """Tests for CSV content parsing."""

    def test_parse_simple_csv(self):
        """Parse a simple CSV string."""
        parser = CSVParser()
        content = """location,volume,speed
Main Street,5000,45
Second Ave,3000,35"""
        
        result = parser.parse_content(content)
        
        assert result.success
        assert result.rows_parsed == 2
        assert len(result.data) == 2
        assert result.columns_detected["location"] == ColumnType.LOCATION
        assert result.columns_detected["volume"] == ColumnType.VOLUME

    def test_parse_csv_with_coordinates(self):
        """Parse CSV with lat/lon columns."""
        parser = CSVParser()
        content = """name,lat,lon,traffic_count
Junction A,12.9172,77.6412,5000
Junction B,12.9200,77.6450,3500"""
        
        result = parser.parse_content(content)
        
        assert result.success
        assert result.rows_parsed == 2
        assert result.columns_detected["lat"] == ColumnType.LATITUDE
        assert result.columns_detected["lon"] == ColumnType.LONGITUDE
        assert result.data[0]["lat"] == 12.9172

    def test_parse_csv_with_comma_numbers(self):
        """Handle volume numbers with commas (e.g., 1,000)."""
        parser = CSVParser()
        content = """location,volume
Main Street,"1,500"
Second Ave,"2,300" """
        
        result = parser.parse_content(content)
        
        assert result.success
        assert result.data[0]["volume"] == 1500
        assert result.data[1]["volume"] == 2300

    def test_parse_empty_content(self):
        """Empty content should fail gracefully."""
        parser = CSVParser()
        result = parser.parse_content("")
        
        assert not result.success
        assert "Empty CSV content" in result.errors[0]

    def test_parse_headers_only(self):
        """CSV with headers but no data should parse."""
        parser = CSVParser()
        content = "location,volume,speed"
        
        result = parser.parse_content(content)
        
        assert result.success
        assert result.rows_parsed == 0


class TestCSVFileOperations:
    """Tests for CSV file operations."""

    def test_parse_file_not_found(self):
        """Non-existent file should fail gracefully."""
        parser = CSVParser()
        result = parser.parse_file(Path("/nonexistent/file.csv"))
        
        assert not result.success
        assert "not found" in result.errors[0].lower()

    def test_parse_real_file(self):
        """Parse an actual CSV file."""
        parser = CSVParser()
        
        # Create temp file
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".csv",
            delete=False,
            encoding="utf-8"
        ) as f:
            f.write("location,volume\nJunction A,5000\nJunction B,3000")
            temp_path = Path(f.name)
        
        try:
            result = parser.parse_file(temp_path)
            assert result.success
            assert result.rows_parsed == 2
        finally:
            temp_path.unlink()


class TestFieldExtraction:
    """Tests for summary field extraction."""

    def test_extract_unique_locations(self):
        """Should count unique locations."""
        parser = CSVParser()
        content = """location,volume
Junction A,1000
Junction B,2000
Junction A,1500"""
        
        result = parser.parse_content(content)
        
        location_field = next(
            (f for f in result.fields if f.field_name == "unique_locations"),
            None
        )
        assert location_field is not None
        assert location_field.value == 2  # A and B

    def test_extract_total_volume(self):
        """Should sum traffic volumes."""
        parser = CSVParser()
        content = """location,volume
Junction A,1000
Junction B,2000"""
        
        result = parser.parse_content(content)
        
        volume_field = next(
            (f for f in result.fields if f.field_name == "total_volume"),
            None
        )
        assert volume_field is not None
        assert volume_field.value == 3000

    def test_extract_average_speed(self):
        """Should calculate average speed."""
        parser = CSVParser()
        content = """location,speed
Junction A,40
Junction B,60"""
        
        result = parser.parse_content(content)
        
        speed_field = next(
            (f for f in result.fields if f.field_name == "average_speed"),
            None
        )
        assert speed_field is not None
        assert speed_field.value == 50.0


class TestEdgeCases:
    """Edge case tests for robustness."""

    def test_max_rows_limit(self):
        """Should respect max_rows limit."""
        parser = CSVParser()
        
        # Create CSV with many rows
        rows = ["location,volume"] + [f"Junction {i},{i*100}" for i in range(100)]
        content = "\n".join(rows)
        
        result = parser.parse_content(content, max_rows=10)
        
        assert result.rows_parsed == 10
        assert "Truncated" in result.warnings[0]

    def test_invalid_numbers(self):
        """Should handle invalid number values."""
        parser = CSVParser()
        content = """location,volume
Junction A,invalid
Junction B,5000"""
        
        result = parser.parse_content(content)
        
        # Should keep invalid as string
        assert result.data[0]["volume"] == "invalid"
        assert result.data[1]["volume"] == 5000

    def test_empty_values(self):
        """Should handle empty cell values."""
        parser = CSVParser()
        content = """location,volume,speed
Junction A,,45
Junction B,5000,"""
        
        result = parser.parse_content(content)
        
        assert result.data[0]["volume"] is None
        assert result.data[1]["speed"] is None

