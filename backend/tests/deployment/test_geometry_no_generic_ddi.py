from pathlib import Path


def test_orchestrator_geometry_stage_uses_recommended_design_family():
    repo_root = Path(__file__).resolve().parents[3]
    orchestrator = repo_root / "backend" / "app" / "agent" / "orchestrator.py"
    text = orchestrator.read_text(encoding="utf-8")

    # Ensure we don't ship the old hardcoded behavior that forces DDI in most runs.
    assert 'elif stage == Stage.GEOMETRY_DESIGN' in text
    assert "recommended_design_id" in text, "Geometry stage must reference recommended_design_id"
    assert "DesignAlternative" in text, "Geometry stage must load the recommended DesignAlternative"

