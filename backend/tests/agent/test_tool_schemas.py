"""
Tests for Tool Schema Definitions.

TASK-5.3 validation tests.
"""

import pytest
from app.agent.tool_schemas import (
    TOOL_SCHEMAS,
    TOOL_SCHEMA_MAP,
    get_tool_schema,
    get_all_tool_schemas,
    validate_tool_input,
    FETCH_OSM_TOPOLOGY_SCHEMA,
    CALCULATE_LWR_SHOCKWAVES_SCHEMA,
    DETECT_BRAESS_PARADOX_SCHEMA,
    GENERATE_GEOMETRY_SVG_SCHEMA,
    VERIFY_IRC_COMPLIANCE_SCHEMA,
)


class TestToolSchemas:
    """Test tool schema definitions."""
    
    def test_all_schemas_present(self):
        """Tool schemas are additive; ensure we have at least the legacy minimum."""
        assert len(TOOL_SCHEMAS) >= 6
    
    def test_schema_structure(self):
        """Test each schema has required fields."""
        for schema in TOOL_SCHEMAS:
            assert "name" in schema
            assert "description" in schema
            assert "parameters" in schema
            
            params = schema["parameters"]
            assert params.get("type") == "object"
            assert "properties" in params
            assert "required" in params
    
    def test_schema_names(self):
        """Test schema names match expected tools."""
        expected_names = {
            "fetch_osm_topology",
            "calculate_lwr_shockwaves",
            "detect_braess_paradox",
            "generate_geometry_svg",
            "verify_irc_compliance",
            "generate_report",
        }
        
        actual_names = {s["name"] for s in TOOL_SCHEMAS}
        assert expected_names.issubset(actual_names)


class TestFetchOSMTopologySchema:
    """Test fetch_osm_topology schema."""
    
    def test_required_fields(self):
        """Test required fields."""
        required = FETCH_OSM_TOPOLOGY_SCHEMA["parameters"]["required"]
        
        assert "job_id" in required
        assert "lat" in required
        assert "lon" in required
        assert "radius_m" in required
    
    def test_coordinate_constraints(self):
        """Test coordinate value constraints."""
        props = FETCH_OSM_TOPOLOGY_SCHEMA["parameters"]["properties"]
        
        # Latitude: -90 to 90
        assert props["lat"]["minimum"] == -90
        assert props["lat"]["maximum"] == 90
        
        # Longitude: -180 to 180
        assert props["lon"]["minimum"] == -180
        assert props["lon"]["maximum"] == 180
    
    def test_radius_constraints(self):
        """Test radius value constraints."""
        props = FETCH_OSM_TOPOLOGY_SCHEMA["parameters"]["properties"]
        
        assert props["radius_m"]["minimum"] == 50
        assert props["radius_m"]["maximum"] == 1500


class TestCalculateLWRSchema:
    """Test calculate_lwr_shockwaves schema."""
    
    def test_required_fields(self):
        """Test required fields."""
        required = CALCULATE_LWR_SHOCKWAVES_SCHEMA["parameters"]["required"]
        
        assert "job_id" in required
    
    def test_minimal_schema(self):
        """Test schema is minimal (only job_id)."""
        props = CALCULATE_LWR_SHOCKWAVES_SCHEMA["parameters"]["properties"]
        
        assert "job_id" in props
        assert len(props) == 1


class TestDetectBraessSchema:
    """Test detect_braess_paradox schema."""
    
    def test_required_fields(self):
        """Test required fields."""
        required = DETECT_BRAESS_PARADOX_SCHEMA["parameters"]["required"]
        
        assert "job_id" in required
        assert "link_id" in required
    
    def test_capacity_increase_optional(self):
        """Test capacity_increase is optional with default."""
        required = DETECT_BRAESS_PARADOX_SCHEMA["parameters"]["required"]
        
        assert "capacity_increase" not in required
    
    def test_capacity_increase_constraints(self):
        """Test capacity increase constraints."""
        props = DETECT_BRAESS_PARADOX_SCHEMA["parameters"]["properties"]
        
        assert props["capacity_increase"]["minimum"] == 1.0
        assert props["capacity_increase"]["maximum"] == 3.0


class TestGenerateGeometrySVGSchema:
    """Test generate_geometry_svg schema."""
    
    def test_design_type_enum(self):
        """Test design_type has enum values."""
        props = GENERATE_GEOMETRY_SVG_SCHEMA["parameters"]["properties"]
        
        enum = props["design_type"]["enum"]
        assert "DDI" in enum
        assert "TURBO" in enum
        assert "SIGNAL" in enum


class TestVerifyIRCComplianceSchema:
    """Test verify_irc_compliance schema."""
    
    def test_standards_enum(self):
        """Test standards has enum values."""
        props = VERIFY_IRC_COMPLIANCE_SCHEMA["parameters"]["properties"]
        
        enum = props["standards"]["items"]["enum"]
        assert "IRC:106" in enum
        assert "IRC:119" in enum


class TestGetToolSchema:
    """Test get_tool_schema function."""
    
    def test_get_existing_schema(self):
        """Test getting existing schema."""
        schema = get_tool_schema("fetch_osm_topology")
        
        assert schema is not None
        assert schema["name"] == "fetch_osm_topology"
    
    def test_get_nonexistent_schema(self):
        """Test getting non-existent schema."""
        schema = get_tool_schema("nonexistent_tool")
        
        assert schema is None


class TestValidateToolInput:
    """Test validate_tool_input function."""
    
    def test_valid_osm_input(self):
        """Test valid fetch_osm_topology input."""
        is_valid, error = validate_tool_input(
            "fetch_osm_topology",
            {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "lat": 12.9172,
                "lon": 77.6412,
                "radius_m": 500,
            }
        )
        
        assert is_valid
        assert error == ""
    
    def test_missing_required_field(self):
        """Test missing required field."""
        is_valid, error = validate_tool_input(
            "fetch_osm_topology",
            {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "lat": 12.9172,
                # missing lon and radius_m
            }
        )
        
        assert not is_valid
        assert "Missing required field" in error
    
    def test_invalid_type(self):
        """Test invalid field type."""
        is_valid, error = validate_tool_input(
            "fetch_osm_topology",
            {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "lat": "not a number",  # Should be number
                "lon": 77.6412,
                "radius_m": 500,
            }
        )
        
        assert not is_valid
        assert "must be a number" in error
    
    def test_value_out_of_range(self):
        """Test value outside constraints."""
        is_valid, error = validate_tool_input(
            "fetch_osm_topology",
            {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "lat": 100,  # Invalid: > 90
                "lon": 77.6412,
                "radius_m": 500,
            }
        )
        
        assert not is_valid
        assert "must be <=" in error
    
    def test_unknown_tool(self):
        """Test unknown tool name."""
        is_valid, error = validate_tool_input(
            "unknown_tool",
            {"foo": "bar"}
        )
        
        assert not is_valid
        assert "Unknown tool" in error
    
    def test_enum_validation(self):
        """Test enum value validation."""
        is_valid, error = validate_tool_input(
            "generate_geometry_svg",
            {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "design_type": "INVALID",  # Not in enum
            }
        )
        
        assert not is_valid
        assert "must be one of" in error
