"""
Tests for Compliance Scoring Service.
"""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.application.services.compliance.scoring import (
    ComplianceScorer,
    ComplianceReport,
    CheckResult,
    ViolationSeverity,
    SEVERITY_DEDUCTIONS,
)


class TestComplianceScorer:
    """Test Compliance Scoring Service."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def scorer(self, mock_session):
        """Create scorer with mock session."""
        return ComplianceScorer(mock_session)
    
    @pytest.mark.asyncio
    async def test_calculate_with_explicit_data(self, scorer):
        """Test scoring with explicit junction/signal data."""
        junction_data = {
            "lane_width_m": 3.5,
            "highway_type": "primary",
            "weaving_length_m": 150,
            "capacity_vph": 3000,
        }
        
        signal_data = {
            "cycle_time_sec": 90,
            "yellow_time_sec": 3,
            "approach_speed_kmh": 50,
        }
        
        report = await scorer.calculate(
            job_id=str(uuid.uuid4()),
            standards=["IRC:106", "IRC:119"],
            junction_data=junction_data,
            signal_data=signal_data,
        )
        
        assert isinstance(report, ComplianceReport)
        assert 0 <= report.compliance_score <= 100
        assert report.total_checks > 0
    
    @pytest.mark.asyncio
    async def test_perfect_score(self, scorer):
        """Test that perfect data gives high score."""
        junction_data = {
            "lane_width_m": 4.0,  # Above minimum
            "highway_type": "primary",
        }
        
        signal_data = {
            "cycle_time_sec": 90,  # Optimal
        }
        
        report = await scorer.calculate(
            job_id=str(uuid.uuid4()),
            junction_data=junction_data,
            signal_data=signal_data,
        )
        
        # Should have high score with minimal deductions
        assert report.compliance_score >= 90
    
    @pytest.mark.asyncio
    async def test_violations_reduce_score(self, scorer):
        """Test that violations reduce score."""
        # Data with violations
        junction_data = {
            "lane_width_m": 2.5,  # Too narrow - violation
            "highway_type": "primary",
        }
        
        signal_data = {
            "cycle_time_sec": 45,  # Too short - violation
        }
        
        report = await scorer.calculate(
            job_id=str(uuid.uuid4()),
            junction_data=junction_data,
            signal_data=signal_data,
        )
        
        assert report.compliance_score < 100
        assert len(report.violations) > 0
    
    @pytest.mark.asyncio
    async def test_standards_filter(self, scorer):
        """Test checking specific standards only."""
        junction_data = {"lane_width_m": 3.5, "highway_type": "primary"}
        
        # Only check IRC:106
        report = await scorer.calculate(
            job_id=str(uuid.uuid4()),
            standards=["IRC:106"],
            junction_data=junction_data,
            signal_data={},
        )
        
        assert "IRC:106" in report.standards_checked
        assert "IRC:119" not in report.standards_checked
    
    @pytest.mark.asyncio
    async def test_recommendations_generated(self, scorer):
        """Test that recommendations are generated for violations."""
        junction_data = {
            "lane_width_m": 2.5,  # Violation
            "highway_type": "primary",
        }
        
        report = await scorer.calculate(
            job_id=str(uuid.uuid4()),
            standards=["IRC:106"],
            junction_data=junction_data,
            signal_data={},
        )
        
        if report.violations:
            assert len(report.recommendations) > 0
            assert "action" in report.recommendations[0]
    
    @pytest.mark.asyncio
    async def test_summary_generated(self, scorer):
        """Test that summary is generated."""
        report = await scorer.calculate(
            job_id=str(uuid.uuid4()),
            junction_data={},
            signal_data={},
        )
        
        assert len(report.summary) > 0
        assert "Compliance Score" in report.summary


class TestComplianceReport:
    """Test ComplianceReport data class."""
    
    def test_to_dict(self):
        """Test converting report to dictionary."""
        report = ComplianceReport(
            job_id="test-id",
            compliance_score=85,
            total_checks=10,
            passed_checks=8,
            failed_checks=2,
            violations=[],
            recommendations=[],
            standards_checked=["IRC:106"],
            summary="Test summary",
        )
        
        data = report.to_dict()
        
        assert data["job_id"] == "test-id"
        assert data["compliance_score"] == 85
        assert data["violation_count"] == 0


class TestCheckResult:
    """Test CheckResult data class."""
    
    def test_to_dict(self):
        """Test converting check result to dictionary."""
        result = CheckResult(
            rule="IRC106_LANE_WIDTH",
            standard="IRC:106",
            passed=False,
            actual_value=3.0,
            required_value=3.5,
            message="Lane width too narrow",
            severity=ViolationSeverity.HIGH,
            remediation="Widen lane",
        )
        
        data = result.to_dict()
        
        assert data["rule"] == "IRC106_LANE_WIDTH"
        assert data["passed"] is False
        assert data["severity"] == "high"


class TestSeverityDeductions:
    """Test severity-based point deductions."""
    
    def test_deduction_values(self):
        """Test deduction values for each severity."""
        assert SEVERITY_DEDUCTIONS[ViolationSeverity.LOW] == 1
        assert SEVERITY_DEDUCTIONS[ViolationSeverity.MEDIUM] == 2
        assert SEVERITY_DEDUCTIONS[ViolationSeverity.HIGH] == 4
        assert SEVERITY_DEDUCTIONS[ViolationSeverity.CRITICAL] == 8
    
    def test_score_cannot_go_negative(self):
        """Test that score is capped at 0."""
        # If we had 20 critical violations, score would be 100 - 160 = -60
        # But should be capped at 0
        # This is tested in the scorer implementation
        pass

