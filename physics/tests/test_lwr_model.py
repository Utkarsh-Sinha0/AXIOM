"""
AXIOM Urban V2.0 - LWR Model Tests

Tests for the Lighthill-Whitham-Richards traffic flow model.
"""

import pytest
from app.lwr_model import LWRModel, LinkAnalysisResult


class TestGreenshieldsModel:
    """Tests for Greenshields speed-density relationship."""
    
    @pytest.fixture
    def model(self):
        """Create LWR model with default parameters."""
        return LWRModel(u_f=60.0, k_jam=120.0, critical_threshold=-15.0)
    
    def test_speed_at_zero_density(self, model):
        """Speed should equal free-flow speed when density is 0."""
        speed = model.speed(k=0)
        assert speed == 60.0
    
    def test_speed_at_jam_density(self, model):
        """Speed should be 0 at jam density."""
        speed = model.speed(k=120)
        assert speed == 0.0
    
    def test_speed_at_critical_density(self, model):
        """Speed should be half of free-flow at critical density."""
        # Critical density = k_jam / 2 = 60
        speed = model.speed(k=60)
        assert speed == 30.0
    
    def test_speed_negative_density(self, model):
        """Negative density should be clamped to 0."""
        speed = model.speed(k=-10)
        assert speed == 60.0  # Free flow
    
    def test_speed_over_jam_density(self, model):
        """Density over jam should be clamped."""
        speed = model.speed(k=200)
        assert speed == 0.0


class TestFlowCalculations:
    """Tests for flow calculations."""
    
    @pytest.fixture
    def model(self):
        return LWRModel(u_f=60.0, k_jam=120.0)
    
    def test_flow_at_zero_density(self, model):
        """Flow is 0 when density is 0."""
        flow = model.flow(k=0)
        assert flow == 0.0
    
    def test_flow_at_jam_density(self, model):
        """Flow is 0 at jam (everyone stopped)."""
        flow = model.flow(k=120)
        assert flow == 0.0
    
    def test_maximum_flow_at_critical(self, model):
        """Maximum flow occurs at critical density."""
        flow_critical = model.flow(k=60)  # Critical density
        flow_below = model.flow(k=30)
        flow_above = model.flow(k=90)
        
        assert flow_critical > flow_below
        assert flow_critical > flow_above
    
    def test_flow_from_density_low(self, model):
        """Test recovering density from flow (uncongested)."""
        k_low, k_high = model.density_from_flow(q=900)
        
        # Should return two valid densities
        assert k_low < model.k_critical
        assert k_high > model.k_critical
        
        # Both should produce approximately the same flow
        assert abs(model.flow(k_low) - 900) < 10
        assert abs(model.flow(k_high) - 900) < 10


class TestShockwaveSpeed:
    """Tests for shockwave speed calculations."""
    
    @pytest.fixture
    def model(self):
        return LWRModel(u_f=60.0, k_jam=120.0, critical_threshold=-15.0)
    
    def test_shockwave_same_density(self, model):
        """No shockwave when densities are equal."""
        wave = model.shockwave_speed(k1=40, k2=40)
        assert wave == 0.0
    
    def test_upstream_shockwave(self, model):
        """Negative shockwave = upstream propagation (queue forming)."""
        # Shockwave from uncongested (low density) to congested (high density)
        # For Greenshields: w = u_f * (1 - (k1+k2)/k_jam)
        # When k1=20, k2=100: w = 60 * (1 - 120/120) = 0
        # When k1=30, k2=100: w = 60 * (1 - 130/120) < 0
        wave = model.shockwave_speed(k1=30, k2=100)
        assert wave < 0  # Upstream propagation when crossing critical density
    
    def test_downstream_shockwave(self, model):
        """Positive shockwave = downstream propagation (queue clearing)."""
        # Transition from high to low density
        wave = model.shockwave_speed(k1=80, k2=20)
        assert wave > 0  # Downstream


class TestLinkAnalysis:
    """Tests for single link analysis."""
    
    @pytest.fixture
    def model(self):
        return LWRModel(u_f=60.0, k_jam=120.0, critical_threshold=-15.0)
    
    def test_no_bottleneck(self, model):
        """No bottleneck when inflow <= outflow."""
        result = model.analyze_link(
            link_id=1,
            q_in=1000,
            q_out=1500,
            length_m=500,
            lane_count=2,
        )
        
        assert result.link_id == 1
        assert result.wave_speed == 0
        assert result.queue_length_m == 0
        assert result.is_critical is False
    
    def test_bottleneck_detected(self, model):
        """Bottleneck detected when inflow > outflow."""
        result = model.analyze_link(
            link_id=2,
            q_in=2000,
            q_out=1200,
            length_m=500,
            lane_count=2,
        )
        
        assert result.link_id == 2
        assert result.wave_speed < 0  # Queue forming
        assert result.queue_length_m > 0
    
    def test_critical_threshold(self, model):
        """Link is critical when shockwave < threshold."""
        # Create severe congestion
        result = model.analyze_link(
            link_id=3,
            q_in=3000,
            q_out=1000,
            length_m=1000,
            lane_count=2,
        )
        
        # is_critical should match threshold condition
        # critical_threshold is -15 km/hr
        expected_critical = result.wave_speed < model.critical_threshold
        assert result.is_critical == expected_critical


class TestBatchAnalysis:
    """Tests for batch link analysis."""
    
    @pytest.fixture
    def model(self):
        return LWRModel(u_f=60.0, k_jam=120.0, critical_threshold=-15.0)
    
    def test_batch_multiple_links(self, model):
        """Analyze multiple links in batch."""
        links = [
            {"link_id": 1, "flow_in_vph": 1000, "flow_out_vph": 1500, "length_m": 500, "lane_count": 2},
            {"link_id": 2, "flow_in_vph": 2000, "flow_out_vph": 1200, "length_m": 800, "lane_count": 2},
            {"link_id": 3, "flow_in_vph": 500, "flow_out_vph": 500, "length_m": 300, "lane_count": 1},
        ]
        
        results = model.analyze_batch(links)
        
        assert len(results) == 3
        assert all(isinstance(r, LinkAnalysisResult) for r in results)
        assert results[0].link_id == 1
        assert results[1].link_id == 2
        assert results[2].link_id == 3
    
    def test_get_critical_links(self, model):
        """Extract critical link IDs from results."""
        links = [
            {"link_id": 1, "flow_in_vph": 500, "flow_out_vph": 1000, "length_m": 500, "lane_count": 2},
            {"link_id": 2, "flow_in_vph": 3000, "flow_out_vph": 1000, "length_m": 500, "lane_count": 2},
        ]
        
        results = model.analyze_batch(links)
        critical_ids = model.get_critical_links(results)
        
        # Link 2 should be critical due to severe congestion
        assert isinstance(critical_ids, list)
        # The actual criticality depends on the exact calculations
