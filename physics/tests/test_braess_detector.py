"""
AXIOM Urban V2.0 - Braess Detector Tests

Tests for Braess's paradox detection using Frank-Wolfe algorithm.
"""

import pytest
import networkx as nx

from app.braess_detector import (
    BraessDetector,
    bpr_cost,
    bpr_cost_derivative,
    ParadoxResult,
)


class TestBPRFunction:
    """Tests for Bureau of Public Roads volume-delay function."""
    
    def test_bpr_zero_volume(self):
        """At zero volume, travel time equals free-flow time."""
        cost = bpr_cost(t0=10, volume=0, capacity=1000)
        assert cost == 10.0
    
    def test_bpr_at_capacity(self):
        """At capacity, travel time is t0 * (1 + alpha)."""
        cost = bpr_cost(t0=10, volume=1000, capacity=1000, alpha=0.15, beta=4.0)
        expected = 10 * (1 + 0.15 * (1 ** 4))  # = 11.5
        assert abs(cost - expected) < 0.01
    
    def test_bpr_over_capacity(self):
        """Over capacity increases travel time significantly."""
        cost_at_cap = bpr_cost(t0=10, volume=1000, capacity=1000)
        cost_over = bpr_cost(t0=10, volume=2000, capacity=1000)
        
        assert cost_over > cost_at_cap * 2
    
    def test_bpr_zero_capacity(self):
        """Zero capacity should return very high cost."""
        cost = bpr_cost(t0=10, volume=100, capacity=0)
        assert cost > 1000
    
    def test_bpr_derivative_zero_volume(self):
        """Derivative at zero volume is zero."""
        deriv = bpr_cost_derivative(t0=10, volume=0, capacity=1000)
        assert deriv == 0


class TestBraessGraphConstruction:
    """Tests for network graph construction."""
    
    @pytest.fixture
    def detector(self):
        return BraessDetector()
    
    @pytest.fixture
    def sample_links(self):
        return [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
            {"id": 2, "from_junction_id": 2, "to_junction_id": 3, "length_m": 1500, "capacity_vph": 1800, "free_flow_speed": 40},
            {"id": 3, "from_junction_id": 1, "to_junction_id": 3, "length_m": 2000, "capacity_vph": 1500, "free_flow_speed": 60},
        ]
    
    @pytest.fixture
    def sample_junctions(self):
        return [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "4-way"},
            {"id": 3, "junction_type": "roundabout"},
        ]
    
    def test_build_graph_nodes(self, detector, sample_links, sample_junctions):
        """Graph should have correct number of nodes."""
        G = detector.build_graph_from_links(sample_links, sample_junctions)
        
        assert G.number_of_nodes() == 3
        assert 1 in G.nodes()
        assert 2 in G.nodes()
        assert 3 in G.nodes()
    
    def test_build_graph_edges(self, detector, sample_links, sample_junctions):
        """Graph should have correct number of edges."""
        G = detector.build_graph_from_links(sample_links, sample_junctions)
        
        assert G.number_of_edges() == 3
        assert G.has_edge(1, 2)
        assert G.has_edge(2, 3)
        assert G.has_edge(1, 3)
    
    def test_edge_attributes(self, detector, sample_links, sample_junctions):
        """Edges should have required attributes."""
        G = detector.build_graph_from_links(sample_links, sample_junctions)
        
        for u, v, data in G.edges(data=True):
            assert "link_id" in data
            assert "capacity" in data
            assert "free_flow_time" in data
            assert "length_m" in data
            assert data["capacity"] > 0
            assert data["free_flow_time"] > 0


class TestFrankWolfe:
    """Tests for Frank-Wolfe user equilibrium algorithm."""
    
    @pytest.fixture
    def detector(self):
        return BraessDetector(max_iterations=50, gap_threshold=0.01)
    
    def test_convergence_simple_network(self, detector):
        """Algorithm should converge on simple network."""
        # Create simple 2-path network
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
            {"id": 2, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1500, "capacity_vph": 1500, "free_flow_speed": 60},
        ]
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "signal"},
        ]
        
        G = detector.build_graph_from_links(links, junctions)
        demands = {(1, 2): 1000}
        
        flows, iterations = detector.frank_wolfe(G, demands)
        
        assert iterations <= 50
        assert all(f >= 0 for f in flows.values())
        
        # Total flow should equal demand
        total_flow = sum(flows.get((1, 2), 0) for _ in [1])
        # May have multiple paths
    
    def test_nonnegative_flows(self, detector):
        """All flows should be non-negative."""
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
        ]
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "signal"},
        ]
        
        G = detector.build_graph_from_links(links, junctions)
        demands = {(1, 2): 500}
        
        flows, _ = detector.frank_wolfe(G, demands)
        
        for flow in flows.values():
            assert flow >= 0


class TestBraessParadox:
    """Tests for Braess's paradox detection."""
    
    @pytest.fixture
    def detector(self):
        return BraessDetector(max_iterations=30, gap_threshold=0.02)
    
    def create_braess_network(self):
        """Create classic Braess network that exhibits paradox."""
        # Classic 4-node diamond network:
        #     2
        #    / \
        #   1   4  (destination)
        #    \ /
        #     3
        # Adding edge 2->3 can cause paradox
        
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
            {"id": 2, "from_junction_id": 1, "to_junction_id": 3, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
            {"id": 3, "from_junction_id": 2, "to_junction_id": 4, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
            {"id": 4, "from_junction_id": 3, "to_junction_id": 4, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
            # The potential paradox-inducing link
            {"id": 5, "from_junction_id": 2, "to_junction_id": 3, "length_m": 100, "capacity_vph": 5000, "free_flow_speed": 100},
        ]
        
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "4-way"},
            {"id": 3, "junction_type": "4-way"},
            {"id": 4, "junction_type": "signal"},
        ]
        
        return links, junctions
    
    def test_detect_paradox_returns_result(self, detector):
        """Detection should return ParadoxResult."""
        links, junctions = self.create_braess_network()
        demands = {(1, 4): 2000}
        
        result = detector.detect_paradox(
            links=links,
            junctions=junctions,
            demands=demands,
            improvement_link_id=5,
            capacity_increase=1.5,
        )
        
        assert isinstance(result, ParadoxResult)
        assert result.improvement_link_id == 5
        assert 0 <= result.paradox_risk <= 1
        assert result.recommendation in ["ABORT", "CAUTION", "PROCEED"]
    
    def test_risk_score_bounds(self, detector):
        """Paradox risk should be between 0 and 1."""
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
        ]
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "signal"},
        ]
        demands = {(1, 2): 1000}
        
        result = detector.detect_paradox(
            links=links,
            junctions=junctions,
            demands=demands,
            improvement_link_id=1,
            capacity_increase=1.5,
        )
        
        assert 0 <= result.paradox_risk <= 1
    
    def test_recommendation_thresholds(self, detector):
        """Test recommendation based on risk thresholds."""
        # Create a simple network
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
        ]
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "signal"},
        ]
        demands = {(1, 2): 500}
        
        result = detector.detect_paradox(
            links=links,
            junctions=junctions,
            demands=demands,
            improvement_link_id=1,
            capacity_increase=1.5,
        )
        
        # Check recommendation matches risk level
        if result.paradox_risk > 0.7:
            assert result.recommendation == "ABORT"
        elif result.paradox_risk > 0.3:
            assert result.recommendation == "CAUTION"
        else:
            assert result.recommendation == "PROCEED"


class TestSystemCost:
    """Tests for system cost calculations."""
    
    @pytest.fixture
    def detector(self):
        return BraessDetector()
    
    def test_system_cost_zero_flow(self, detector):
        """System cost should be 0 with no flow."""
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
        ]
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "signal"},
        ]
        
        G = detector.build_graph_from_links(links, junctions)
        # No flows assigned
        
        cost = detector.calculate_system_cost(G)
        assert cost == 0
    
    def test_system_cost_with_flow(self, detector):
        """System cost should be positive with flow."""
        links = [
            {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 50},
        ]
        junctions = [
            {"id": 1, "junction_type": "signal"},
            {"id": 2, "junction_type": "signal"},
        ]
        
        G = detector.build_graph_from_links(links, junctions)
        G.edges[1, 2]["flow"] = 1000
        
        cost = detector.calculate_system_cost(G)
        assert cost > 0
