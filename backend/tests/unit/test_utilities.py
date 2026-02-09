"""
Unit Tests for Utility Functions
Sprint 6: Testing & Quality Assurance - S6-T1

Test coverage for utility functions and helpers.
"""

import json
import pytest
from datetime import datetime, timedelta

from app.core.utils import (
    validate_coordinates,
    validate_radius,
    validate_email,
    format_duration_seconds,
    format_file_size_bytes,
    format_currency_inr,
    format_percentage,
    format_phone_indian,
    iso_to_datetime,
    datetime_to_iso,
    format_datetime_relative,
    add_business_days,
    is_weekend,
    slugify,
    truncate_string,
    generate_random_string,
    extract_numbers,
    haversine_distance_km,
    percentage_change,
    round_to_nearest,
    compound_interest,
    safe_json_loads,
    safe_json_dumps,
    flatten_json,
    deep_get,
)


class TestValidationUtils:
    """Test validation utility functions."""

    def test_validate_coordinates_valid(self):
        """Test coordinate validation with valid inputs."""
        assert validate_coordinates(12.9716, 77.5946) is True
        assert validate_coordinates(0, 0) is True
        assert validate_coordinates(-90, -180) is True
        assert validate_coordinates(90, 180) is True
        assert validate_coordinates(45.0, -122.4) is True

    def test_validate_coordinates_invalid(self):
        """Test coordinate validation with invalid inputs."""
        assert validate_coordinates(91, 0) is False  # Invalid latitude
        assert validate_coordinates(-91, 0) is False  # Invalid latitude
        assert validate_coordinates(0, 181) is False  # Invalid longitude
        assert validate_coordinates(0, -181) is False  # Invalid longitude
        assert validate_coordinates(1000, 1000) is False

    def test_validate_radius_valid(self):
        """Test radius validation with valid inputs."""
        assert validate_radius(50) is True
        assert validate_radius(500) is True
        assert validate_radius(1000) is True
        assert validate_radius(1500) is True

    def test_validate_radius_invalid(self):
        """Test radius validation with invalid inputs."""
        assert validate_radius(49) is False
        assert validate_radius(1501) is False
        assert validate_radius(0) is False
        assert validate_radius(-1000) is False

    def test_validate_email_valid(self):
        """Test email validation with valid inputs."""
        assert validate_email("test@example.com") is True
        assert validate_email("user.name+tag@domain.co.uk") is True
        assert validate_email("user123@test-domain.org") is True

    def test_validate_email_invalid(self):
        """Test email validation with invalid inputs."""
        assert validate_email("invalid-email") is False
        assert validate_email("@domain.com") is False
        assert validate_email("user@") is False
        assert validate_email("user@domain") is False
        assert validate_email("") is False


class TestFormatUtils:
    """Test formatting utility functions."""

    def test_format_duration_seconds(self):
        """Test duration formatting from seconds."""
        assert format_duration_seconds(30) == "30s"
        assert format_duration_seconds(60) == "1m"
        assert format_duration_seconds(120) == "2m"
        assert format_duration_seconds(3600) == "1h"
        assert format_duration_seconds(3660) == "1h 1m"
        assert format_duration_seconds(7200) == "2h"

    def test_format_file_size_bytes(self):
        """Test file size formatting."""
        assert format_file_size_bytes(512) == "512.0 B"
        assert format_file_size_bytes(1024) == "1.0 KB"
        assert format_file_size_bytes(1536) == "1.5 KB"
        assert format_file_size_bytes(1024 * 1024) == "1.0 MB"
        assert format_file_size_bytes(1024 * 1024 * 1024) == "1.0 GB"

    def test_format_currency_inr(self):
        """Test Indian Rupee formatting."""
        assert format_currency_inr(1000) == "\u20b91,000.00"
        assert format_currency_inr(1500.75) == "\u20b91,500.75"
        assert format_currency_inr(1000000) == "\u20b91,000,000.00"

    def test_format_percentage(self):
        """Test percentage formatting."""
        assert format_percentage(25.5) == "25.5%"
        assert format_percentage(33.333, 2) == "33.33%"
        assert format_percentage(100) == "100.0%"

    def test_format_phone_number(self):
        """Test phone number formatting."""
        assert format_phone_indian("9876543210") == "+91 98765 43210"
        assert format_phone_indian("+919876543210") == "+91 98765 43210"
        assert format_phone_indian("1234567890") == "+91 12345 67890"


class TestDateTimeUtils:
    """Test date and time utility functions."""

    def test_iso_to_datetime(self):
        """Test ISO string to datetime conversion."""
        test_time = "2024-01-15T10:30:00Z"
        result = iso_to_datetime(test_time)
        assert isinstance(result, datetime)
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 10
        assert result.minute == 30

    def test_datetime_to_iso(self):
        """Test datetime to ISO string conversion."""
        test_dt = datetime(2024, 1, 15, 10, 30, 0)
        result = datetime_to_iso(test_dt)
        assert "2024-01-15T10:30:00" in result

    def test_format_datetime_relative(self):
        """Test relative datetime formatting."""
        mock_now = datetime(2024, 1, 15, 12, 0, 0)

        test_dt = datetime(2024, 1, 14, 12, 0, 0)
        assert format_datetime_relative(test_dt, now=mock_now) == "1 days ago"

        test_dt = datetime(2024, 1, 15, 10, 0, 0)
        assert format_datetime_relative(test_dt, now=mock_now) == "2 hours ago"

        test_dt = datetime(2024, 1, 15, 11, 30, 0)
        assert format_datetime_relative(test_dt, now=mock_now) == "30 minutes ago"

    def test_add_business_days(self):
        """Test business day calculation."""
        monday = datetime(2024, 1, 15)  # Monday
        result = add_business_days(monday, 3)
        assert result.weekday() == 3  # Thursday

    def test_is_weekend(self):
        """Test weekend detection."""
        saturday = datetime(2024, 1, 13)  # Saturday
        sunday = datetime(2024, 1, 14)    # Sunday
        monday = datetime(2024, 1, 15)    # Monday

        assert is_weekend(saturday) is True
        assert is_weekend(sunday) is True
        assert is_weekend(monday) is False


class TestStringUtils:
    """Test string utility functions."""

    def test_slugify_string(self):
        """Test string slugification."""
        assert slugify("Hello World") == "hello-world"
        assert slugify("Test String With Spaces") == "test-string-with-spaces"
        assert slugify("Special!@#$%^&*()Characters") == "special-characters"
        assert slugify("  Leading and Trailing  ") == "leading-and-trailing"

    def test_truncate_string(self):
        """Test string truncation."""
        assert truncate_string("Short text", 20) == "Short text"
        assert truncate_string("This is a very long text", 15) == "This is a ve..."
        assert truncate_string("Medium length", 10, "...") == "Medium..."

    def test_generate_random_string(self):
        """Test random string generation."""
        result = generate_random_string(10)
        assert len(result) == 10
        assert all(c.isalnum() for c in result)

    def test_extract_numbers_from_string(self):
        """Test extracting numbers from string."""
        assert extract_numbers("abc123def456") == [123, 456]
        assert extract_numbers("No numbers here") == []
        assert extract_numbers("2024-01-15") == [2024, 1, 15]
        assert extract_numbers("Price: \u20b91,500.75") == [1, 500, 75]


class TestMathUtils:
    """Test mathematical utility functions."""

    def test_calculate_distance_haversine(self):
        """Test Haversine distance calculation."""
        bangalore_lat, bangalore_lon = 12.9716, 77.5946
        chennai_lat, chennai_lon = 13.0827, 80.2707

        distance = haversine_distance_km(bangalore_lat, bangalore_lon, chennai_lat, chennai_lon)
        assert 280 <= distance <= 320  # Approximate range

    def test_calculate_percentage_change(self):
        """Test percentage change calculation."""
        assert percentage_change(100, 150) == 50.0
        assert percentage_change(100, 50) == -50.0
        assert percentage_change(100, 100) == 0.0
        assert percentage_change(0, 100) == float('inf')

    def test_round_to_nearest(self):
        """Test rounding to nearest multiple."""
        assert round_to_nearest(123, 10) == 120
        assert round_to_nearest(125, 10) == 130
        assert round_to_nearest(127, 5) == 125
        assert round_to_nearest(1500, 100) == 1500

    def test_calculate_compound_interest(self):
        """Test compound interest calculation."""
        result = compound_interest(1000, 5, 2)
        expected = 1000 * (1 + 0.05) ** 2
        assert abs(result - expected) < 0.01


class TestJsonUtils:
    """Test JSON utility functions."""

    def test_safe_json_loads(self):
        """Test safe JSON loading."""
        valid_json = '{"key": "value", "number": 123}'
        invalid_json = '{"invalid": json}'

        assert safe_json_loads(valid_json) == {"key": "value", "number": 123}
        assert safe_json_loads(invalid_json) == {}
        assert safe_json_loads("") == {}

    def test_safe_json_dumps(self):
        """Test safe JSON dumping."""
        valid_obj = {"key": "value", "number": 123}
        invalid_obj = {"key": object()}

        result1 = safe_json_dumps(valid_obj)
        result2 = safe_json_dumps(invalid_obj)

        assert json.loads(result1) == valid_obj
        assert result2 == "{}"

    def test_flatten_json(self):
        """Test JSON flattening."""
        nested_json = {
            "user": {
                "name": "John",
                "address": {
                    "city": "Bangalore",
                    "country": "India"
                }
            },
            "age": 30
        }

        result = flatten_json(nested_json)
        expected = {
            "user.name": "John",
            "user.address.city": "Bangalore",
            "user.address.country": "India",
            "age": 30
        }

        assert result == expected

    def test_deep_get_from_json(self):
        """Test deep value extraction from JSON."""
        data = {
            "user": {
                "profile": {
                    "name": "John",
                    "email": "john@example.com"
                }
            }
        }

        assert deep_get(data, "user.profile.name") == "John"
        assert deep_get(data, "user.profile.email") == "john@example.com"
        assert deep_get(data, "user.profile.phone", "N/A") == "N/A"
        assert deep_get(data, "nonexistent.key", "default") == "default"
