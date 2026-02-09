"""
Tests for Junction Design Models

Sprint 6 Task S6-T1 verification.
"""

import pytest

from app.models.junction_designs import (
    JunctionDesign,
    DesignCategory,
    DesignSource,
    DesignCapacity,
    DesignDimensions,
    IRCCompliance,
    ComplianceLevel,
    LaneConfiguration,
    SignalPhase,
    PedestrianFacility,
    DesignLibrary,
    DesignMatch,
    GeometryType,
)


class TestDesignCategory:
    """Tests for DesignCategory enum."""

    def test_categories_exist(self):
        """All expected categories should exist."""
        assert DesignCategory.SIGNALIZED
        assert DesignCategory.UNSIGNALIZED
        assert DesignCategory.ROUNDABOUT
        assert DesignCategory.GRADE_SEPARATED


class TestDesignSource:
    """Tests for DesignSource enum."""

    def test_irc_sources(self):
        """IRC sources should exist."""
        assert DesignSource.IRC_106.value == "IRC:106"
        assert DesignSource.IRC_119.value == "IRC:119"
        assert DesignSource.IRC_92.value == "IRC:92"

    def test_international_sources(self):
        """International sources should exist."""
        assert DesignSource.MUTCD
        assert DesignSource.DMRB
        assert DesignSource.NACTO


class TestIRCCompliance:
    """Tests for IRCCompliance."""

    def test_create_compliance(self):
        """Should create compliance record."""
        compliance = IRCCompliance(
            irc_code="IRC:106",
            clause_ref="5.3",
            compliance_level=ComplianceLevel.FULL,
        )
        assert compliance.irc_code == "IRC:106"
        assert compliance.compliance_level == ComplianceLevel.FULL


class TestLaneConfiguration:
    """Tests for LaneConfiguration."""

    def test_validate_lanes(self):
        """Should validate lane count."""
        config = LaneConfiguration(
            approach_id="N",
            total_lanes=3,
            left_turn_lanes=1,
            through_lanes=2,
            right_turn_lanes=0,
        )
        assert config.validate_lanes() is True

    def test_invalid_lanes(self):
        """Should detect invalid lane count."""
        config = LaneConfiguration(
            approach_id="N",
            total_lanes=2,
            left_turn_lanes=1,
            through_lanes=2,
            right_turn_lanes=1,
        )
        assert config.validate_lanes() is False


class TestDesignCapacity:
    """Tests for DesignCapacity."""

    def test_default_values(self):
        """Should have sensible defaults."""
        capacity = DesignCapacity()
        assert capacity.min_volume_vph >= 0
        assert capacity.max_volume_vph > capacity.min_volume_vph


class TestJunctionDesign:
    """Tests for JunctionDesign."""

    @pytest.fixture
    def sample_design(self) -> JunctionDesign:
        """Create sample design for testing."""
        return JunctionDesign(
            id="test-roundabout",
            name="Test Roundabout",
            category=DesignCategory.ROUNDABOUT,
            source=DesignSource.IRC_106,
            description="Test roundabout design",
            use_case="Testing purposes",
            geometry_type=GeometryType.ROUNDABOUT,
            approaches=4,
            capacity=DesignCapacity(
                min_volume_vph=1000,
                max_volume_vph=3000,
                optimal_volume_vph=2000,
            ),
            irc_compliance=IRCCompliance(
                irc_code="IRC:106",
                clause_ref="5.3",
                compliance_level=ComplianceLevel.FULL,
            ),
        )

    def test_is_irc_compliant(self, sample_design):
        """Should detect IRC compliance."""
        assert sample_design.is_irc_compliant is True

    def test_not_irc_compliant(self):
        """Should detect non-compliance."""
        design = JunctionDesign(
            id="test",
            name="Test",
            category=DesignCategory.SIGNALIZED,
            source=DesignSource.MUTCD,
            description="Test",
            use_case="Test",
            geometry_type=GeometryType.CROSS,
        )
        assert design.is_irc_compliant is False

    def test_is_signalized(self):
        """Should detect signalized design."""
        design = JunctionDesign(
            id="test",
            name="Test Signal",
            category=DesignCategory.SIGNALIZED,
            source=DesignSource.IRC_92,
            description="Test",
            use_case="Test",
            geometry_type=GeometryType.CROSS,
        )
        assert design.is_signalized is True

    def test_matches_volume(self, sample_design):
        """Should match volume in range."""
        assert sample_design.matches_volume(2000) is True
        assert sample_design.matches_volume(500) is False
        assert sample_design.matches_volume(5000) is False

    def test_matches_approaches(self, sample_design):
        """Should match approach count."""
        assert sample_design.matches_approaches(4) is True
        assert sample_design.matches_approaches(3) is False

    def test_to_summary_dict(self, sample_design):
        """Should create summary dict."""
        summary = sample_design.to_summary_dict()
        assert summary["id"] == "test-roundabout"
        assert summary["name"] == "Test Roundabout"
        assert summary["is_irc_compliant"] is True


class TestDesignMatch:
    """Tests for DesignMatch."""

    def test_is_direct_match(self):
        """Should detect direct match."""
        design = JunctionDesign(
            id="test",
            name="Test",
            category=DesignCategory.ROUNDABOUT,
            source=DesignSource.IRC_106,
            description="Test",
            use_case="Test",
            geometry_type=GeometryType.ROUNDABOUT,
        )
        
        match = DesignMatch(
            design=design,
            match_score=0.95,
            match_reasons=["Good fit"],
            modifications_needed=[],
        )
        assert match.is_direct_match is True

    def test_not_direct_match(self):
        """Should detect non-direct match."""
        design = JunctionDesign(
            id="test",
            name="Test",
            category=DesignCategory.ROUNDABOUT,
            source=DesignSource.IRC_106,
            description="Test",
            use_case="Test",
            geometry_type=GeometryType.ROUNDABOUT,
        )
        
        match = DesignMatch(
            design=design,
            match_score=0.7,
            modifications_needed=["Add pedestrian crossings"],
        )
        assert match.is_direct_match is False


class TestDesignLibrary:
    """Tests for DesignLibrary."""

    @pytest.fixture
    def sample_library(self) -> DesignLibrary:
        """Create sample library."""
        designs = [
            JunctionDesign(
                id="roundabout-1",
                name="Roundabout 1",
                category=DesignCategory.ROUNDABOUT,
                source=DesignSource.IRC_106,
                description="Test",
                use_case="Test",
                geometry_type=GeometryType.ROUNDABOUT,
                irc_compliance=IRCCompliance(
                    irc_code="IRC:106",
                    clause_ref="5.3",
                    compliance_level=ComplianceLevel.FULL,
                ),
            ),
            JunctionDesign(
                id="signal-1",
                name="Signal 1",
                category=DesignCategory.SIGNALIZED,
                source=DesignSource.MUTCD,
                description="Test",
                use_case="Test",
                geometry_type=GeometryType.CROSS,
            ),
        ]
        return DesignLibrary(designs=designs)

    def test_get_by_id(self, sample_library):
        """Should get design by ID."""
        design = sample_library.get_by_id("roundabout-1")
        assert design is not None
        assert design.name == "Roundabout 1"

    def test_get_by_id_not_found(self, sample_library):
        """Should return None for unknown ID."""
        assert sample_library.get_by_id("unknown") is None

    def test_get_by_category(self, sample_library):
        """Should filter by category."""
        roundabouts = sample_library.get_by_category(DesignCategory.ROUNDABOUT)
        assert len(roundabouts) == 1
        assert roundabouts[0].id == "roundabout-1"

    def test_get_irc_compliant(self, sample_library):
        """Should filter IRC compliant."""
        irc = sample_library.get_irc_compliant()
        assert len(irc) == 1
        assert irc[0].id == "roundabout-1"
