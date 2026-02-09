"""
Tests for Agent Stages.

TASK-5.1 validation tests.
"""

import pytest
from app.agent.stages import Stage, can_transition, STAGE_TRANSITIONS


class TestStageEnum:
    """Test Stage enum."""
    
    def test_stage_order(self):
        """Test stages are in correct order."""
        stages = list(Stage)
        
        assert stages[0] == Stage.INIT
        assert Stage.DONE in stages
        assert Stage.FAILED in stages
    
    def test_stage_count(self):
        """Stages are additive; ensure we have at least the legacy minimum."""
        assert len(Stage) >= 9
    
    def test_all_stages_exist(self):
        """Test expected (legacy + new) stages exist."""
        expected = [
            # Legacy core
            "INIT",
            "OSM_FETCH",
            "PHYSICS_BASELINE",
            "BRAESS_ANALYSIS",
            "GEOMETRY_DESIGN",
            "COMPLIANCE",
            "REPORT",
            "DONE",
            "FAILED",
            # Additive stages (v3+)
            "VALIDATION",
            "BASELINE",
            "DESIGN_EXPLORATION",
            "SUMO_DETAILED",
            "DESIGN_COMPARISON",
            "TRIAL_PLANNING",
        ]
        
        for stage_name in expected:
            assert hasattr(Stage, stage_name)


class TestStageProgress:
    """Test progress_percent method."""
    
    def test_init_progress(self):
        """INIT should be 0%."""
        assert Stage.progress_percent(Stage.INIT) == 0
    
    def test_physics_baseline_progress(self):
        """PHYSICS_BASELINE should be between 0 and 100."""
        p = Stage.progress_percent(Stage.PHYSICS_BASELINE)
        assert 0 < p < 100
    
    def test_done_progress(self):
        """DONE should be 100%."""
        assert Stage.progress_percent(Stage.DONE) == 100
    
    def test_failed_progress(self):
        """FAILED should also be 100% (terminal)."""
        assert Stage.progress_percent(Stage.FAILED) == 100
    
    def test_progress_increases(self):
        """Progress should increase through stages."""
        stages = [
            Stage.INIT,
            Stage.VALIDATION,
            Stage.OSM_FETCH,
            Stage.BASELINE,
            Stage.PHYSICS_BASELINE,
            Stage.BRAESS_ANALYSIS,
            Stage.DESIGN_EXPLORATION,
            Stage.SUMO_DETAILED,
            Stage.DESIGN_COMPARISON,
            Stage.GEOMETRY_DESIGN,
            Stage.COMPLIANCE,
            Stage.TRIAL_PLANNING,
            Stage.REPORT,
            Stage.DONE,
        ]
        
        prev_progress = -1
        for stage in stages:
            progress = Stage.progress_percent(stage)
            assert progress >= prev_progress
            prev_progress = progress


class TestTerminalStages:
    """Test is_terminal method."""
    
    def test_done_is_terminal(self):
        """DONE should be terminal."""
        assert Stage.is_terminal(Stage.DONE)
    
    def test_failed_is_terminal(self):
        """FAILED should be terminal."""
        assert Stage.is_terminal(Stage.FAILED)
    
    def test_init_is_not_terminal(self):
        """INIT should not be terminal."""
        assert not Stage.is_terminal(Stage.INIT)
    
    def test_physics_is_not_terminal(self):
        """Middle stages should not be terminal."""
        assert not Stage.is_terminal(Stage.PHYSICS_BASELINE)
        assert not Stage.is_terminal(Stage.BRAESS_ANALYSIS)


class TestStageTransitions:
    """Test next_stage method."""
    
    def test_init_to_validation(self):
        """INIT -> VALIDATION."""
        assert Stage.next_stage(Stage.INIT) == Stage.VALIDATION
    
    def test_validation_to_osm_fetch(self):
        """VALIDATION -> OSM_FETCH."""
        assert Stage.next_stage(Stage.VALIDATION) == Stage.OSM_FETCH

    def test_osm_fetch_to_baseline(self):
        """OSM_FETCH -> BASELINE."""
        assert Stage.next_stage(Stage.OSM_FETCH) == Stage.BASELINE

    def test_report_to_done(self):
        """REPORT -> DONE."""
        assert Stage.next_stage(Stage.REPORT) == Stage.DONE
    
    def test_done_has_no_next(self):
        """DONE has no next stage."""
        assert Stage.next_stage(Stage.DONE) is None
    
    def test_failed_has_no_next(self):
        """FAILED has no next stage."""
        assert Stage.next_stage(Stage.FAILED) is None


class TestStageFromString:
    """Test from_string method."""
    
    def test_valid_stage(self):
        """Test parsing valid stage name."""
        assert Stage.from_string("INIT") == Stage.INIT
        assert Stage.from_string("PHYSICS_BASELINE") == Stage.PHYSICS_BASELINE
    
    def test_case_insensitive(self):
        """Test case insensitivity."""
        assert Stage.from_string("init") == Stage.INIT
        assert Stage.from_string("Physics_Baseline") == Stage.PHYSICS_BASELINE
    
    def test_invalid_stage(self):
        """Test invalid stage name returns None."""
        assert Stage.from_string("INVALID") is None
        assert Stage.from_string("") is None


class TestStageDisplayName:
    """Test display_name property."""
    
    def test_display_names_exist(self):
        """All stages should have display names."""
        for stage in Stage:
            assert stage.display_name is not None
            assert len(stage.display_name) > 0
    
    def test_display_name_format(self):
        """Display names should be human-readable."""
        assert Stage.INIT.display_name == "Initializing"
        assert Stage.DONE.display_name == "Complete"


class TestStageToolName:
    """Test tool_name property."""
    
    def test_osm_fetch_tool(self):
        """OSM_FETCH has fetch_osm_topology tool."""
        assert Stage.OSM_FETCH.tool_name == "fetch_osm_topology"
    
    def test_physics_tool(self):
        """PHYSICS_BASELINE has calculate_lwr_shockwaves tool."""
        assert Stage.PHYSICS_BASELINE.tool_name == "calculate_lwr_shockwaves"
    
    def test_init_no_tool(self):
        """INIT has no tool."""
        assert Stage.INIT.tool_name is None
    
    def test_done_no_tool(self):
        """DONE has no tool."""
        assert Stage.DONE.tool_name is None


class TestCanTransition:
    """Test can_transition function."""
    
    def test_valid_transition(self):
        """Test valid transitions."""
        assert can_transition(Stage.INIT, Stage.VALIDATION)
        assert can_transition(Stage.VALIDATION, Stage.OSM_FETCH)
        assert can_transition(Stage.PHYSICS_BASELINE, Stage.BRAESS_ANALYSIS)
    
    def test_can_transition_to_failed(self):
        """Any stage can transition to FAILED."""
        for stage in Stage:
            if stage not in {Stage.DONE, Stage.FAILED}:
                assert can_transition(stage, Stage.FAILED)
    
    def test_invalid_transition(self):
        """Test invalid transitions."""
        assert not can_transition(Stage.INIT, Stage.DONE)
        assert not can_transition(Stage.PHYSICS_BASELINE, Stage.OSM_FETCH)
    
    def test_terminal_no_transition(self):
        """Terminal stages can't transition."""
        assert not can_transition(Stage.DONE, Stage.INIT)
        assert not can_transition(Stage.FAILED, Stage.INIT)
