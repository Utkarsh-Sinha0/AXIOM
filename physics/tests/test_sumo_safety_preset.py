import xml.etree.ElementTree as ET
from pathlib import Path


def test_max_safety_does_not_reduce_lanes():
    # Keep this test small and deterministic: just assert the current contract in
    # _apply_scenario_net_adjustments() for max_safety.
    from physics.app.sumo_service import _apply_scenario_net_adjustments

    net_xml = """<?xml version="1.0" encoding="UTF-8"?>
<net>
  <edge id="e1" speed="13.9" numLanes="3"/>
  <edge id="e2" speed="13.9" numLanes="2"/>
  <edge id=":internal" function="internal" speed="13.9" numLanes="1"/>
</net>
"""
    tmp = Path(__file__).parent / "_tmp_net.xml"
    tmp.write_text(net_xml, encoding="utf-8")
    try:
        _apply_scenario_net_adjustments(str(tmp), "max_safety")
        root = ET.parse(tmp).getroot()
        edges = {e.get("id"): e for e in root.findall("edge")}
        assert edges["e1"].get("numLanes") == "3"
        assert edges["e2"].get("numLanes") == "2"
    finally:
        try:
            tmp.unlink()
        except Exception:
            pass


def test_max_safety_scaling_is_mild():
    # Guardrail against reintroducing extreme scaling factors.
    from physics.app.sumo_service import SCENARIO_GLOBAL_SCALING

    safety = SCENARIO_GLOBAL_SCALING["max_safety"]
    assert 1.0 <= float(safety["tau_factor"]) <= 1.25
    assert 1.0 <= float(safety["minGap_factor"]) <= 1.25
    assert 0.8 <= float(safety["accel_factor"]) <= 1.0

