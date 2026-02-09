"""
AXIOM Urban V2.0 - Report Generation Tool Tests

Tests for the report generation agent tool.
"""

import uuid
import pytest
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from app.agent.tools.report import ReportGenerationTool


class TestReportGenerationTool:
    """Tests for ReportGenerationTool class."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def mock_job(self):
        """Create mock analysis job."""
        job = Mock()
        job.id = uuid.uuid4()
        job.status = "completed"
        job.input_params = {"lat": 12.9172, "lon": 77.6412, "radius_m": 500}
        job.started_at = datetime.utcnow()
        job.completed_at = datetime.utcnow()
        return job
    
    @pytest.fixture
    def mock_corridor(self):
        """Create mock corridor."""
        corridor = Mock()
        corridor.id = uuid.uuid4()
        corridor.node_count = 15
        corridor.edge_count = 20
        return corridor
    
    @pytest.fixture
    def mock_report(self):
        """Create mock generated report."""
        report = Mock()
        report.compliance_score = 85
        report.recommendations = [
            {"priority": "high", "category": "IRC:106", "rule": "lane_width", "issue": "Test", "action": "Fix it"}
        ]
        report.geometry_svgs = {"J1": "<svg>test</svg>"}
        report.summary_markdown = "Test summary"
        return report
    
    @pytest.mark.asyncio
    async def test_execute_success(self, mock_session, mock_job, mock_corridor, mock_report):
        """Test successful report generation."""
        tool = ReportGenerationTool(mock_session)
        
        # Mock database lookups
        mock_session.get.return_value = mock_job
        
        def make_result(one=None, all_items=None):
            result = MagicMock()
            result.scalar_one_or_none.return_value = one
            result.scalars.return_value.all.return_value = all_items or []
            return result

        # Report generation has grown more DB reads over time (additive changes).
        # Make the mock resilient by returning empty results after the scripted ones.
        scripted_results = [
            make_result(one=mock_corridor),  # corridor
            make_result(one=mock_report),    # generated report
            make_result(all_items=[]),       # physics results
            make_result(all_items=[]),       # links
            make_result(one=None),           # braess analysis
            make_result(one=mock_corridor),  # report data corridor
            make_result(all_items=[]),       # report data junctions
            make_result(all_items=[]),       # report data links
            make_result(all_items=[]),       # report data physics
            make_result(one=mock_report),    # report data report
            make_result(one=mock_report),    # update report summary
        ]

        async def _execute_side_effect(*args, **kwargs):
            if scripted_results:
                return scripted_results.pop(0)
            return make_result(one=None, all_items=[])

        mock_session.execute.side_effect = _execute_side_effect
        
        # Mock PDF generator and storage
        with patch.object(tool.pdf_generator, 'generate', new_callable=AsyncMock) as mock_gen:
            with patch.object(tool.pdf_generator, 'generate_html', new_callable=AsyncMock) as mock_html:
                with patch.object(tool.storage, 'save', new_callable=AsyncMock) as mock_save:
                    mock_gen.return_value = b"%PDF-test"
                    mock_html.return_value = "<html>test</html>"
                    mock_save.return_value = {
                        "success": True,
                        "pdf_path": "/var/lib/axiom/reports/test.pdf",
                        "file_size_kb": 100,
                    }
                    
                    result = await tool.execute(job_id=str(mock_job.id))
        
        assert result["success"] is True
        assert result["pdf_url"] is not None
        assert result["file_size_kb"] > 0
    
    @pytest.mark.asyncio
    async def test_execute_job_not_found(self, mock_session):
        """Test when job doesn't exist."""
        tool = ReportGenerationTool(mock_session)
        
        # Mock job not found
        mock_session.get.return_value = None
        
        result = await tool.execute(job_id=str(uuid.uuid4()))
        
        assert result["success"] is False
        assert "error" in result
    
    @pytest.mark.asyncio
    async def test_execute_invalid_job_id(self, mock_session):
        """Test with invalid job ID."""
        tool = ReportGenerationTool(mock_session)
        
        result = await tool.execute(job_id="not-a-valid-uuid")
        
        assert result["success"] is False
        assert "error_type" in result
        assert result["error_type"] == "validation"
    
    @pytest.mark.asyncio
    async def test_execute_pdf_generation_error(self, mock_session, mock_job, mock_corridor, mock_report):
        """Test handling of PDF generation errors."""
        tool = ReportGenerationTool(mock_session)
        
        mock_session.get.return_value = mock_job
        
        def make_result(one=None, all_items=None):
            result = MagicMock()
            result.scalar_one_or_none.return_value = one
            result.scalars.return_value.all.return_value = all_items or []
            return result

        mock_session.execute.side_effect = [
            make_result(one=mock_corridor),
            make_result(one=mock_report),
            make_result(all_items=[]),
            make_result(all_items=[]),
            make_result(one=None),
            make_result(one=mock_corridor),
            make_result(all_items=[]),
            make_result(all_items=[]),
            make_result(all_items=[]),
            make_result(one=mock_report),
            make_result(one=mock_report),
        ]
        
        from app.application.services.pdf_generator import PDFGenerationError
        with patch.object(tool.pdf_generator, 'generate', side_effect=PDFGenerationError("Font not found")):
            result = await tool.execute(job_id=str(mock_job.id))
        
        assert result["success"] is False
        assert "pdf_generation" in result.get("error_type", "") or "PDF" in result.get("error", "")
    
    @pytest.mark.asyncio
    async def test_execute_storage_error(self, mock_session, mock_job, mock_corridor, mock_report):
        """Test handling of storage errors."""
        tool = ReportGenerationTool(mock_session)
        
        mock_session.get.return_value = mock_job
        
        def make_result(one=None, all_items=None):
            result = MagicMock()
            result.scalar_one_or_none.return_value = one
            result.scalars.return_value.all.return_value = all_items or []
            return result

        mock_session.execute.side_effect = [
            make_result(one=mock_corridor),
            make_result(one=mock_report),
            make_result(all_items=[]),
            make_result(all_items=[]),
            make_result(one=None),
            make_result(one=mock_corridor),
            make_result(all_items=[]),
            make_result(all_items=[]),
            make_result(all_items=[]),
            make_result(one=mock_report),
            make_result(one=mock_report),
        ]
        
        with patch.object(tool.pdf_generator, 'generate', new_callable=AsyncMock) as mock_gen:
            with patch.object(tool.storage, 'save', new_callable=AsyncMock) as mock_save:
                mock_gen.return_value = b"%PDF-test"
                mock_save.return_value = {
                    "success": False,
                    "error": "Permission denied",
                }
                
                result = await tool.execute(job_id=str(mock_job.id))
        
        assert result["success"] is False


class TestReportContextBuilding:
    """Tests for report context building."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.mark.asyncio
    async def test_generate_summary_with_critical_links(self, mock_session):
        """Test summary generation with critical links."""
        tool = ReportGenerationTool(mock_session)
        
        mock_job = Mock()
        mock_job.input_params = {"lat": 12.9172, "lon": 77.6412, "radius_m": 500}
        
        mock_corridor = Mock()
        mock_corridor.node_count = 10
        mock_corridor.edge_count = 15
        
        critical_links = [
            {"link_id": 1, "shockwave_speed": -25.0},
            {"link_id": 2, "shockwave_speed": -18.0},
        ]
        
        mock_report = Mock()
        mock_report.compliance_score = 85
        
        summary = tool._generate_summary(
            mock_job, mock_corridor, critical_links, None, mock_report
        )
        
        assert "12.9172" in summary
        assert "2" in summary  # 2 critical links
        assert "85" in summary  # compliance score
    
    @pytest.mark.asyncio
    async def test_generate_summary_with_braess_high_risk(self, mock_session):
        """Test summary generation with high Braess risk."""
        tool = ReportGenerationTool(mock_session)
        
        mock_job = Mock()
        mock_job.input_params = {"lat": 12.9, "lon": 77.6, "radius_m": 500}
        
        braess_analysis = {
            "paradox_risk": 0.85,
            "recommendation": "ABORT",
        }
        
        mock_report = Mock()
        mock_report.compliance_score = 75
        
        summary = tool._generate_summary(
            mock_job, None, [], braess_analysis, mock_report
        )
        
        assert "HIGH" in summary or "85%" in summary
        assert "paradox" in summary.lower()

    @pytest.mark.asyncio
    async def test_build_report_context_without_reasoning_trace_attr(self, mock_session):
        """Context build should work when GeneratedReport has no reasoning_trace field."""
        tool = ReportGenerationTool(mock_session)

        mock_job = SimpleNamespace(
            id=uuid.uuid4(),
            input_params={"lat": 12.9, "lon": 77.6, "radius_m": 500},
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )
        mock_corridor = SimpleNamespace(node_count=4, edge_count=6)
        mock_report = SimpleNamespace(
            compliance_score=88,
            recommendations=[],
            validation_plan=None,
            location_name=None,
            methodology_text=None,
            before_metrics=None,
            after_metrics=None,
            detailed_recommendations=None,
            geometry_svgs={},
        )

        mock_session.get.return_value = mock_job

        def make_result(one=None):
            result = MagicMock()
            result.scalar_one_or_none.return_value = one
            return result

        mock_session.execute.side_effect = [
            make_result(one=mock_corridor),  # corridor lookup
            make_result(one=mock_report),    # generated report lookup
        ]

        with patch.object(tool, "_get_critical_links", new=AsyncMock(return_value=[])):
            with patch.object(tool, "_get_braess_analysis", new=AsyncMock(return_value=None)):
                with patch.object(tool, "_get_reasoning_trace", new=AsyncMock(return_value=[{"step": 1, "stage": "INIT"}])):
                    with patch.object(tool, "_get_design_alternative_data", new=AsyncMock(return_value=({}, []))):
                        with patch.object(tool, "_get_design_alternatives", new=AsyncMock(return_value=[])):
                            with patch.object(tool, "_get_design_comparisons", new=AsyncMock(return_value=[])):
                                with patch.object(tool, "_get_baseline_metrics", new=AsyncMock(return_value=None)):
                                    with patch.object(tool, "_get_after_metrics", new=AsyncMock(return_value=None)):
                                        with patch.object(tool, "_get_cost_benefit_summary", new=AsyncMock(return_value=None)):
                                            context = await tool._build_report_context(mock_job.id)

        assert context is not None
        assert context["reasoning_trace"] == [{"step": 1, "stage": "INIT"}]

    @pytest.mark.asyncio
    async def test_get_braess_analysis_handles_decimal_risk(self, mock_session):
        """Braess analysis should support Decimal paradox_risk values."""
        tool = ReportGenerationTool(mock_session)

        result_obj = MagicMock()
        result_obj.scalar_one_or_none.return_value = SimpleNamespace(
            link_id=10,
            paradox_risk=Decimal("0.8"),
        )
        mock_session.execute.return_value = result_obj

        analysis = await tool._get_braess_analysis(uuid.uuid4())

        assert analysis is not None
        assert analysis["paradox_risk"] == 0.8
        assert analysis["recommendation"] == "ABORT"
        assert analysis["system_cost_delta_pct"] == pytest.approx(6.0)

    @pytest.mark.asyncio
    async def test_get_baseline_metrics_supports_avg_field_names(self, mock_session):
        """Baseline metrics mapping should accept avg_* schema fields."""
        tool = ReportGenerationTool(mock_session)

        mock_baseline = SimpleNamespace(
            avg_los="D",
            avg_delay_sec=Decimal("42.5"),
            avg_queue_length_m=Decimal("110.0"),
            throughput_vph=1800,
            safety_score=Decimal("76.2"),
            pedestrian_los="C",
        )
        mock_session.scalar.return_value = mock_baseline

        baseline_metrics = await tool._get_baseline_metrics(uuid.uuid4())

        assert baseline_metrics is not None
        assert baseline_metrics["baseline_los"] == "D"
        assert baseline_metrics["delay_sec"] == pytest.approx(42.5)
        assert baseline_metrics["queue_length_m"] == pytest.approx(110.0)
        assert baseline_metrics["queue_m"] == pytest.approx(110.0)
        assert baseline_metrics["los"] == "D"

    @pytest.mark.asyncio
    async def test_cost_benefit_summary_includes_template_keys(self, mock_session):
        """Cost-benefit summary should always include keys used by report template."""
        tool = ReportGenerationTool(mock_session)

        baseline_metrics = {"delay_sec": 50.0}
        after_metrics = {"delay_sec": 35.0}
        summary = await tool._get_cost_benefit_summary(baseline_metrics, after_metrics)

        assert summary is not None
        assert "implementation_cost" in summary
        assert "annual_benefit" in summary
        assert "benefit_cost_ratio" in summary
        assert "payback_years" in summary

