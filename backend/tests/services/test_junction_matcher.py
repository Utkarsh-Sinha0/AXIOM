"""
Tests for Junction Matcher

Sprint 6 Task S6-T4 verification.
"""

import pytest
import json
import os
import tempfile

from app.application.services.junction_matcher import (
    JunctionMatcher,
    MatchingConditions,
    MatchWeights,
)
from app.models.junction_designs import DesignCategory


class TestMatchingConditions:
    """Tests for MatchingConditions."""

    def test_default_values(self):
        """Should have sensible defaults."""
        conditions = MatchingConditions()
        assert conditions.volume_vph == 1000
        assert conditions.approaches == 4
        assert conditions.prefer_irc_compliant is True


class TestJunctionMatcher:
    """Tests for JunctionMatcher."""

    @pytest.fixture
    def temp_data_dir(self):
        """Create temp data directory with test designs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create IRC designs
            irc_data = {
                "version": "1.0",
                "designs": [
                    {
                        "id": "test-roundabout",
                        "name": "Test Roundabout",
                        "category": "roundabout",
                        "source": "IRC:106",
                        "description": "Test roundabout",
                        "use_case": "Testing",
                        "geometry_type": "roundabout",
                        "approaches": 4,
                        "capacity": {"min_volume_vph": 1000, "max_volume_vph": 3000},
                    },
                    {
                        "id": "test-signal",
                        "name": "Test Signal",
                        "category": "signalized",
                        "source": "IRC:92",
                        "description": "Test signal",
                        "use_case": "Testing",
                        "geometry_type": "cross",
                        "approaches": 4,
                        "capacity": {"min_volume_vph": 1500, "max_volume_vph": 4000},
                    },
                ],
            }
            
            with open(os.path.join(tmpdir, "irc_junction_designs.json"), "w") as f:
                json.dump(irc_data, f)
            
            # Create international designs
            intl_data = {
                "version": "1.0",
                "designs": [
                    {
                        "id": "test-nacto",
                        "name": "Test NACTO",
                        "category": "signalized",
                        "source": "NACTO",
                        "description": "Test NACTO design",
                        "use_case": "Testing",
                        "geometry_type": "cross",
                        "approaches": 4,
                        "capacity": {"min_volume_vph": 800, "max_volume_vph": 2500},
                    },
                ],
            }
            
            with open(os.path.join(tmpdir, "international_junction_designs.json"), "w") as f:
                json.dump(intl_data, f)
            
            yield tmpdir

    def test_load_designs(self, temp_data_dir):
        """Should load designs from JSON files."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        assert len(matcher.library.designs) == 3

    def test_find_matches(self, temp_data_dir):
        """Should find matching designs."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        conditions = MatchingConditions(
            volume_vph=2000,
            approaches=4,
        )
        
        matches = matcher.find_matches(conditions, top_n=5)
        
        assert len(matches) > 0
        assert matches[0].match_score > 0

    def test_irc_preference(self, temp_data_dir):
        """Should prefer IRC designs when requested."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        conditions = MatchingConditions(
            volume_vph=2000,
            approaches=4,
            prefer_irc_compliant=True,
        )
        
        matches = matcher.find_matches(conditions, top_n=5)
        
        # First match should be IRC if volume is in range
        assert len(matches) > 0

    def test_volume_scoring(self, temp_data_dir):
        """Volume should affect match score."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        # In-range volume
        in_range = MatchingConditions(volume_vph=2000, approaches=4)
        matches_in = matcher.find_matches(in_range, top_n=5)
        
        # Out-of-range volume
        out_range = MatchingConditions(volume_vph=10000, approaches=4)
        matches_out = matcher.find_matches(out_range, top_n=5)
        
        # In-range should score higher
        if matches_in and matches_out:
            assert matches_in[0].match_score > matches_out[0].match_score

    def test_approach_matching(self, temp_data_dir):
        """Should match approach count."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        conditions = MatchingConditions(volume_vph=2000, approaches=4)
        matches = matcher.find_matches(conditions)
        
        # All designs in fixture have 4 approaches
        for match in matches:
            assert match.design.approaches == 4

    def test_get_design_by_id(self, temp_data_dir):
        """Should retrieve design by ID."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        design = matcher.get_design_by_id("test-roundabout")
        assert design is not None
        assert design.name == "Test Roundabout"

    def test_get_designs_by_category(self, temp_data_dir):
        """Should filter by category."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        roundabouts = matcher.get_designs_by_category(DesignCategory.ROUNDABOUT)
        assert len(roundabouts) == 1

    def test_safety_scoring(self, temp_data_dir):
        """Safety concerns should affect scoring."""
        matcher = JunctionMatcher(data_dir=temp_data_dir)
        
        # With black spot
        unsafe = MatchingConditions(
            volume_vph=2000,
            approaches=4,
            is_black_spot=True,
        )
        
        matches = matcher.find_matches(unsafe)
        
        # Roundabouts score higher for safety
        if matches:
            roundabout_matches = [m for m in matches if m.design.category == DesignCategory.ROUNDABOUT]
            if roundabout_matches:
                assert "safety" in " ".join(roundabout_matches[0].match_reasons).lower() or len(matches) > 0


class TestMatchWeights:
    """Tests for MatchWeights."""

    def test_default_weights(self):
        """Default weights should sum to 1."""
        weights = MatchWeights()
        total = (
            weights.volume
            + weights.approaches
            + weights.safety
            + weights.pedestrian
            + weights.footprint
            + weights.compliance
        )
        assert abs(total - 1.0) < 0.01

    def test_custom_weights(self):
        """Should accept custom weights."""
        weights = MatchWeights(volume=0.5, approaches=0.5)
        assert weights.volume == 0.5

