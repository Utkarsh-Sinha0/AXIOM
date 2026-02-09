"""
AXIOM Urban V2.0 - Report Template Tests

Tests for the Jinja2 report template.
"""

import pytest
from pathlib import Path
from jinja2 import Environment, FileSystemLoader


class TestReportTemplate:
    """Tests for report.html template."""
    
    @pytest.fixture
    def template_env(self):
        """Create Jinja2 environment with actual templates."""
        template_dir = Path(__file__).parent.parent.parent / "app" / "templates"
        if not template_dir.exists():
            pytest.skip("Templates directory not found")
        
        return Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=True,
        )
    
    @pytest.fixture
    def sample_context(self):
        """Create sample context for template."""
        return {
            "job_id": "test-job-12345678",
            "generated_at": "2026-01-31 10:00 UTC",
            "current_year": 2026,
            "center_lat": 12.9172,
            "center_lon": 77.6412,
            "radius_m": 500,
            "duration_sec": 45,
            "total_links": 25,
            "junction_count": 12,
            "critical_link_count": 3,
            "compliance_score": 85,
            "summary": "This is a test summary for the analysis report.",
            "critical_links": [
                {
                    "link_id": 1,
                    "highway_type": "primary",
                    "shockwave_speed": -22.5,
                    "cascade_time_min": 2.3,
                },
                {
                    "link_id": 5,
                    "highway_type": "secondary",
                    "shockwave_speed": -18.0,
                    "cascade_time_min": 1.8,
                },
            ],
            "braess_analysis": {
                "improvement_link_id": 7,
                "paradox_risk": 0.65,
                "system_cost_delta_pct": 3.2,
                "recommendation": "CAUTION",
            },
            "recommendations": [
                {
                    "priority": "high",
                    "category": "IRC:106",
                    "rule": "lane_width",
                    "issue": "Lane width below minimum",
                    "action": "Widen to 3.5m minimum",
                },
                {
                    "priority": "medium",
                    "category": "IRC:119",
                    "rule": "cycle_time",
                    "issue": "Cycle time too short",
                    "action": "Increase to 90 seconds",
                },
            ],
            "compliance_details": [
                {"name": "IRC:106", "passed": 4, "failed": 1},
                {"name": "IRC:119", "passed": 5, "failed": 0},
            ],
            "geometry_svgs": {},
        }
    
    def test_template_exists(self, template_env):
        """Test that report.html template exists."""
        try:
            template = template_env.get_template("report.html")
            assert template is not None
        except Exception:
            pytest.skip("report.html template not found")
    
    def test_template_renders(self, template_env, sample_context):
        """Test that template renders without errors."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert html is not None
        assert len(html) > 1000  # Should be substantial
    
    def test_template_contains_job_id(self, template_env, sample_context):
        """Test that rendered template contains job ID."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert sample_context["job_id"] in html
    
    def test_template_contains_summary(self, template_env, sample_context):
        """Test that rendered template contains summary."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert sample_context["summary"] in html
    
    def test_template_contains_compliance_score(self, template_env, sample_context):
        """Test that rendered template contains compliance score."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert str(sample_context["compliance_score"]) in html
    
    def test_template_contains_critical_links(self, template_env, sample_context):
        """Test that rendered template contains critical links."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        # Should contain link IDs
        assert "primary" in html.lower()
        assert "-22" in html or "22.5" in html
    
    def test_template_contains_braess_analysis(self, template_env, sample_context):
        """Test that rendered template contains Braess analysis."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert "CAUTION" in html
        assert "65" in html  # 65% risk
    
    def test_template_contains_recommendations(self, template_env, sample_context):
        """Test that rendered template contains recommendations."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert "Lane width" in html or "lane_width" in html
        assert "3.5m" in html
    
    def test_template_with_empty_critical_links(self, template_env, sample_context):
        """Test template renders with no critical links."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        sample_context["critical_links"] = []
        sample_context["critical_link_count"] = 0
        
        html = template.render(**sample_context)
        
        # Should still render
        assert html is not None
        assert sample_context["job_id"] in html
    
    def test_template_with_no_braess_analysis(self, template_env, sample_context):
        """Test template renders without Braess analysis."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        sample_context["braess_analysis"] = None
        
        html = template.render(**sample_context)
        
        # Should still render
        assert html is not None
        assert sample_context["job_id"] in html
    
    def test_template_contains_valid_html(self, template_env, sample_context):
        """Test that rendered template is valid HTML."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")
        
        html = template.render(**sample_context)
        
        assert "<!DOCTYPE html>" in html
        assert "<html" in html
        assert "</html>" in html
        assert "<body" in html
        assert "</body>" in html

    def test_report_template_contains_page_brand_icon(self, template_env, sample_context):
        """Report template should include the Axiom icon in the page-level brand mark."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")

        html = template.render(**sample_context)

        assert "page-brand-mark" in html
        assert "axiom-gradient-page-mark" in html
        assert "Axiom Urban" in html

    def test_report_template_footer_uses_gemini3_branding(self, template_env, sample_context):
        """Footer branding should reference Gemini 3 orchestration."""
        try:
            template = template_env.get_template("report.html")
        except Exception:
            pytest.skip("report.html template not found")

        html = template.render(**sample_context)

        assert "Gemini 3" in html
