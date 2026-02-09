from pathlib import Path


def test_report_official_template_exists_and_is_used():
    repo_root = Path(__file__).resolve().parents[3]

    template = repo_root / "backend" / "app" / "templates" / "report_official.html"
    assert template.exists(), "Missing backend/app/templates/report_official.html"

    report_tool = repo_root / "backend" / "app" / "agent" / "tools" / "report.py"
    text = report_tool.read_text(encoding="utf-8")
    assert "report_official.html" in text, "Report tool must generate single-point PDFs using report_official.html"


def test_report_official_template_has_weasyprint_safe_tables():
    repo_root = Path(__file__).resolve().parents[3]
    template = repo_root / "backend" / "app" / "templates" / "report_official.html"
    text = template.read_text(encoding="utf-8")

    # Prevent the classic WeasyPrint overflow failure mode.
    assert "page-break-inside: avoid" not in text, "Avoid global table page-break-inside: avoid in the official template"
    assert "table-layout: fixed" in text, "Tables must be fixed-layout to avoid overflow"
    assert "overflow-wrap: anywhere" in text, "Cells must allow wrapping to avoid overflow"
    assert "thead { display: table-header-group; }" in text, "Repeat headers across pages"

