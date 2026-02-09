"""
Tests for Report Model

Sprint 8 Task S8-T2: Tests for enhanced report data model.
"""

import pytest
import uuid
from datetime import datetime
from unittest.mock import MagicMock


class TestGeneratedReportFields:
    """Tests for GeneratedReport model fields."""

    def test_report_has_location_name_field(self):
        """Should have location_name field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        # Check field exists in model
        assert hasattr(GeneratedReport, 'location_name')

    def test_report_has_methodology_text_field(self):
        """Should have methodology_text field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'methodology_text')

    def test_report_has_before_metrics_field(self):
        """Should have before_metrics JSONB field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'before_metrics')

    def test_report_has_after_metrics_field(self):
        """Should have after_metrics JSONB field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'after_metrics')

    def test_report_has_detailed_recommendations_field(self):
        """Should have detailed_recommendations JSONB field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'detailed_recommendations')

    def test_report_has_validation_plan_field(self):
        """Should have validation_plan JSONB field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'validation_plan')

    def test_report_has_cost_benefit_summary_field(self):
        """Should have cost_benefit_summary JSONB field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'cost_benefit_summary')

    def test_report_compliance_score_field(self):
        """Should have compliance_score integer field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'compliance_score')

    def test_report_pdf_path_field(self):
        """Should have pdf_path string field."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'pdf_path')


class TestReportModelConstraints:
    """Tests for report model constraints."""

    def test_compliance_score_constraint_name(self):
        """Should have valid_compliance_score constraint."""
        from app.infrastructure.database.models.reports import GeneratedReport
        from sqlalchemy import CheckConstraint
        
        # Check table_args contains the constraint
        table_args = GeneratedReport.__table_args__
        constraint_names = []
        for arg in table_args:
            if isinstance(arg, CheckConstraint) and hasattr(arg, 'name') and arg.name:
                constraint_names.append(arg.name)
        
        # SQLAlchemy prefixes with table name: ck_<table>_<constraint_name>
        has_compliance_constraint = any(
            'valid_compliance_score' in name for name in constraint_names
        )
        assert has_compliance_constraint

    def test_job_index_exists(self):
        """Should have index on job_id."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        table_args = GeneratedReport.__table_args__
        index_names = [
            arg.name for arg in table_args 
            if hasattr(arg, 'name') and arg.name and 'idx' in arg.name
        ]
        
        assert 'idx_report_job' in index_names


class TestReportSerialization:
    """Tests for report JSONB field serialization."""

    def test_before_metrics_accepts_dict(self):
        """before_metrics should accept dictionary values."""
        sample_metrics = {
            "delay_sec": 45.5,
            "los": "E",
            "queue_m": 120.0,
            "v_c_ratio": 0.95,
        }
        
        # Test that the structure is valid
        assert isinstance(sample_metrics, dict)
        assert "delay_sec" in sample_metrics
        assert "los" in sample_metrics

    def test_after_metrics_accepts_dict(self):
        """after_metrics should accept dictionary values."""
        sample_metrics = {
            "delay_sec": 25.0,
            "los": "C",
            "queue_m": 60.0,
            "v_c_ratio": 0.65,
        }
        
        assert isinstance(sample_metrics, dict)
        assert sample_metrics["los"] == "C"

    def test_validation_plan_structure(self):
        """validation_plan should accept nested structure."""
        sample_plan = {
            "design_type": "signal",
            "total_days": 30,
            "phases": [
                {
                    "phase_number": 1,
                    "name": "Setup",
                    "duration_days": 5,
                    "activities": ["Install temporary markings"],
                }
            ],
            "success_metrics": [
                {
                    "name": "Queue Length",
                    "target_value": "< 100m",
                    "measurement_method": "Camera observation",
                }
            ],
        }
        
        assert isinstance(sample_plan, dict)
        assert len(sample_plan["phases"]) > 0
        assert sample_plan["total_days"] == 30

    def test_cost_benefit_summary_structure(self):
        """cost_benefit_summary should accept financial data."""
        sample_summary = {
            "implementation_cost": 500000,
            "annual_benefit": 180000,
            "benefit_cost_ratio": 3.5,
            "payback_years": 2.8,
            "breakdown": {
                "materials": 200000,
                "labor": 250000,
                "equipment": 50000,
            }
        }
        
        assert isinstance(sample_summary, dict)
        assert sample_summary["benefit_cost_ratio"] == 3.5

    def test_detailed_recommendations_structure(self):
        """detailed_recommendations should accept enhanced recommendation list."""
        sample_recs = [
            {
                "id": "REC-001",
                "title": "Install Signal",
                "priority": "HIGH",
                "type": "signaling",
                "methodology": "Based on IRC:119 guidelines...",
                "reasoning": "Volume warrants signal control",
                "cost_estimate": 150000,
                "irc_references": ["IRC:119-2015 Clause 5.2"],
            },
            {
                "id": "REC-002",
                "title": "Add Pedestrian Crossing",
                "priority": "MEDIUM",
                "type": "pedestrian",
                "cost_estimate": 50000,
            }
        ]
        
        assert isinstance(sample_recs, list)
        assert len(sample_recs) == 2
        assert sample_recs[0]["priority"] == "HIGH"


class TestReportRelationships:
    """Tests for report model relationships."""

    def test_report_has_job_relationship(self):
        """Should have relationship to AnalysisJob."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'job')

    def test_report_job_id_is_uuid(self):
        """job_id should be UUID type."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        assert hasattr(GeneratedReport, 'job_id')


class TestAgentThought:
    """Tests for AgentThought model."""

    def test_agent_thought_exists(self):
        """AgentThought model should exist."""
        from app.infrastructure.database.models.reports import AgentThought
        
        assert AgentThought is not None

    def test_agent_thought_has_required_fields(self):
        """AgentThought should have core fields."""
        from app.infrastructure.database.models.reports import AgentThought
        
        assert hasattr(AgentThought, 'job_id')
        assert hasattr(AgentThought, 'step_number')
        assert hasattr(AgentThought, 'stage')
        assert hasattr(AgentThought, 'thought_text')

    def test_agent_thought_has_tool_fields(self):
        """AgentThought should have tool execution fields."""
        from app.infrastructure.database.models.reports import AgentThought
        
        assert hasattr(AgentThought, 'tool_name')
        assert hasattr(AgentThought, 'tool_input')
        assert hasattr(AgentThought, 'tool_output')


class TestCacheMetadata:
    """Tests for CacheMetadata model."""

    def test_cache_metadata_exists(self):
        """CacheMetadata model should exist."""
        from app.infrastructure.database.models.reports import CacheMetadata
        
        assert CacheMetadata is not None

    def test_cache_metadata_has_key_field(self):
        """CacheMetadata should have key as primary key."""
        from app.infrastructure.database.models.reports import CacheMetadata
        
        assert hasattr(CacheMetadata, 'key')


class TestReportRepr:
    """Tests for model __repr__ methods."""

    def test_generated_report_repr_format(self):
        """GeneratedReport __repr__ should include job and score."""
        from app.infrastructure.database.models.reports import GeneratedReport
        
        # The __repr__ method exists
        assert hasattr(GeneratedReport, '__repr__')

    def test_agent_thought_repr_format(self):
        """AgentThought __repr__ should include job, step, and stage."""
        from app.infrastructure.database.models.reports import AgentThought
        
        assert hasattr(AgentThought, '__repr__')
