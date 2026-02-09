"""
Tests for Road Type Taxonomy

Sprint 1 Task S1-T1: Verify OSM highway tag to road type mapping.
"""

import pytest
from app.models.road_types import (
    RoadType,
    OSM_HIGHWAY_MAPPING,
    ROAD_TYPE_DISPLAY_NAMES,
    ROAD_TYPE_DESCRIPTIONS,
    get_road_type_for_highway,
    get_osm_filter_tags,
)


class TestRoadTypeEnum:
    """Tests for RoadType enum."""

    def test_road_type_values(self):
        """Verify all road type values exist."""
        assert RoadType.HIGHWAY.value == "highway"
        assert RoadType.ARTERIAL.value == "arterial"
        assert RoadType.COLLECTOR.value == "collector"
        assert RoadType.LOCAL.value == "local"
        assert RoadType.ALL.value == "all"

    def test_road_type_is_string_enum(self):
        """RoadType should be usable as string."""
        assert str(RoadType.HIGHWAY) == "RoadType.HIGHWAY"
        assert RoadType.HIGHWAY.value == "highway"

    def test_from_osm_tag_motorway(self):
        """Motorway tags should map to HIGHWAY."""
        assert RoadType.from_osm_tag("motorway") == RoadType.HIGHWAY
        assert RoadType.from_osm_tag("motorway_link") == RoadType.HIGHWAY
        assert RoadType.from_osm_tag("trunk") == RoadType.HIGHWAY
        assert RoadType.from_osm_tag("trunk_link") == RoadType.HIGHWAY

    def test_from_osm_tag_arterial(self):
        """Primary/secondary tags should map to ARTERIAL."""
        assert RoadType.from_osm_tag("primary") == RoadType.ARTERIAL
        assert RoadType.from_osm_tag("primary_link") == RoadType.ARTERIAL
        assert RoadType.from_osm_tag("secondary") == RoadType.ARTERIAL
        assert RoadType.from_osm_tag("secondary_link") == RoadType.ARTERIAL

    def test_from_osm_tag_collector(self):
        """Tertiary tags should map to COLLECTOR."""
        assert RoadType.from_osm_tag("tertiary") == RoadType.COLLECTOR
        assert RoadType.from_osm_tag("tertiary_link") == RoadType.COLLECTOR

    def test_from_osm_tag_local(self):
        """Residential/minor tags should map to LOCAL."""
        assert RoadType.from_osm_tag("residential") == RoadType.LOCAL
        assert RoadType.from_osm_tag("unclassified") == RoadType.LOCAL
        assert RoadType.from_osm_tag("living_street") == RoadType.LOCAL
        assert RoadType.from_osm_tag("service") == RoadType.LOCAL

    def test_from_osm_tag_unknown(self):
        """Unknown tags should return None."""
        assert RoadType.from_osm_tag("footway") is None
        assert RoadType.from_osm_tag("cycleway") is None
        assert RoadType.from_osm_tag("path") is None
        assert RoadType.from_osm_tag("unknown") is None

    def test_get_osm_tags_highway(self):
        """Get OSM tags for HIGHWAY type."""
        tags = RoadType.get_osm_tags(RoadType.HIGHWAY)
        assert "motorway" in tags
        assert "motorway_link" in tags
        assert "trunk" in tags
        assert "trunk_link" in tags
        assert len(tags) == 4

    def test_get_osm_tags_arterial(self):
        """Get OSM tags for ARTERIAL type."""
        tags = RoadType.get_osm_tags(RoadType.ARTERIAL)
        assert "primary" in tags
        assert "secondary" in tags
        assert len(tags) == 4

    def test_get_osm_tags_collector(self):
        """Get OSM tags for COLLECTOR type."""
        tags = RoadType.get_osm_tags(RoadType.COLLECTOR)
        assert "tertiary" in tags
        assert "tertiary_link" in tags
        assert len(tags) == 2

    def test_get_osm_tags_local(self):
        """Get OSM tags for LOCAL type."""
        tags = RoadType.get_osm_tags(RoadType.LOCAL)
        assert "residential" in tags
        assert "unclassified" in tags
        assert len(tags) == 4

    def test_get_osm_tags_all(self):
        """Get OSM tags for ALL type returns all tags."""
        tags = RoadType.get_osm_tags(RoadType.ALL)
        assert len(tags) == len(OSM_HIGHWAY_MAPPING)


class TestOSMMapping:
    """Tests for OSM highway mapping completeness."""

    def test_all_mappings_valid(self):
        """All mapping values should be valid RoadType."""
        for tag, road_type in OSM_HIGHWAY_MAPPING.items():
            assert isinstance(road_type, RoadType)
            assert road_type in RoadType

    def test_common_tags_mapped(self):
        """Common OSM highway tags should be mapped."""
        common_tags = [
            "motorway", "trunk", "primary", "secondary",
            "tertiary", "residential", "unclassified"
        ]
        for tag in common_tags:
            assert tag in OSM_HIGHWAY_MAPPING, f"Missing mapping for {tag}"


class TestDisplayData:
    """Tests for display names and descriptions."""

    def test_all_road_types_have_display_names(self):
        """All RoadType values should have display names."""
        for road_type in RoadType:
            assert road_type in ROAD_TYPE_DISPLAY_NAMES

    def test_all_road_types_have_descriptions(self):
        """All RoadType values should have descriptions."""
        for road_type in RoadType:
            assert road_type in ROAD_TYPE_DESCRIPTIONS


class TestHelperFunctions:
    """Tests for helper functions."""

    def test_get_road_type_for_highway(self):
        """Test convenience function."""
        assert get_road_type_for_highway("motorway") == RoadType.HIGHWAY
        assert get_road_type_for_highway("primary") == RoadType.ARTERIAL
        assert get_road_type_for_highway("unknown") is None

    def test_get_osm_filter_tags_single(self):
        """Get filter tags for single road type."""
        tags = get_osm_filter_tags([RoadType.HIGHWAY])
        assert "motorway" in tags
        assert "residential" not in tags

    def test_get_osm_filter_tags_multiple(self):
        """Get filter tags for multiple road types."""
        tags = get_osm_filter_tags([RoadType.HIGHWAY, RoadType.ARTERIAL])
        assert "motorway" in tags
        assert "primary" in tags
        assert "tertiary" not in tags

    def test_get_osm_filter_tags_all(self):
        """Get filter tags with ALL includes everything."""
        tags = get_osm_filter_tags([RoadType.ALL])
        assert len(tags) == len(OSM_HIGHWAY_MAPPING)

    def test_get_osm_filter_tags_no_duplicates(self):
        """Filter tags should not have duplicates."""
        tags = get_osm_filter_tags([RoadType.HIGHWAY, RoadType.HIGHWAY])
        assert len(tags) == len(set(tags))


class TestEdgeCases:
    """Edge case tests for robustness."""

    def test_from_osm_tag_empty_string(self):
        """Empty string should return None."""
        assert RoadType.from_osm_tag("") is None

    def test_from_osm_tag_none_handling(self):
        """None input should be handled gracefully."""
        # This tests implicit behavior - None would fail key lookup
        try:
            result = RoadType.from_osm_tag(None)
            assert result is None
        except (TypeError, KeyError):
            pass  # Expected - None is not a valid key

    def test_from_osm_tag_case_sensitivity(self):
        """OSM tags are case-sensitive, uppercase should not match."""
        assert RoadType.from_osm_tag("MOTORWAY") is None
        assert RoadType.from_osm_tag("Motorway") is None
        assert RoadType.from_osm_tag("motorway") == RoadType.HIGHWAY

    def test_from_osm_tag_whitespace(self):
        """Tags with whitespace should not match."""
        assert RoadType.from_osm_tag(" motorway") is None
        assert RoadType.from_osm_tag("motorway ") is None
        assert RoadType.from_osm_tag(" primary ") is None

    def test_get_osm_filter_tags_empty_list(self):
        """Empty list should return empty list."""
        tags = get_osm_filter_tags([])
        assert tags == []

    def test_get_osm_filter_tags_all_road_types(self):
        """All road types should return comprehensive list."""
        all_types = [RoadType.HIGHWAY, RoadType.ARTERIAL, RoadType.COLLECTOR, RoadType.LOCAL]
        tags = get_osm_filter_tags(all_types)
        # Should have all mapped tags
        assert "motorway" in tags
        assert "primary" in tags
        assert "tertiary" in tags
        assert "residential" in tags

    def test_get_osm_tags_consistency(self):
        """Tags returned by get_osm_tags should all map back to same type."""
        for road_type in [RoadType.HIGHWAY, RoadType.ARTERIAL, RoadType.COLLECTOR, RoadType.LOCAL]:
            tags = RoadType.get_osm_tags(road_type)
            for tag in tags:
                mapped_type = RoadType.from_osm_tag(tag)
                assert mapped_type == road_type, f"Tag {tag} maps to {mapped_type}, expected {road_type}"

    def test_osm_highway_mapping_completeness(self):
        """Verify all RoadType values (except ALL) have mapped tags."""
        for road_type in [RoadType.HIGHWAY, RoadType.ARTERIAL, RoadType.COLLECTOR, RoadType.LOCAL]:
            tags = RoadType.get_osm_tags(road_type)
            assert len(tags) > 0, f"No tags mapped for {road_type}"

    def test_road_type_enum_iteration(self):
        """Ensure all enum values are iterable."""
        count = 0
        for road_type in RoadType:
            count += 1
            assert road_type.value is not None
        assert count == 5  # HIGHWAY, ARTERIAL, COLLECTOR, LOCAL, ALL

    def test_road_type_from_string_value(self):
        """Test creating RoadType from string value."""
        assert RoadType("highway") == RoadType.HIGHWAY
        assert RoadType("arterial") == RoadType.ARTERIAL
        assert RoadType("collector") == RoadType.COLLECTOR
        assert RoadType("local") == RoadType.LOCAL
        assert RoadType("all") == RoadType.ALL

    def test_invalid_road_type_string(self):
        """Invalid string should raise ValueError."""
        with pytest.raises(ValueError):
            RoadType("invalid")
        with pytest.raises(ValueError):
            RoadType("HIGHWAY")  # Case matters

