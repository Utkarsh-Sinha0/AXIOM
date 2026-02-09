"""
AXIOM Urban V2.0 - Braess's Paradox Detection

Detects situations where adding road capacity can worsen overall network
performance due to selfish user routing behavior.

Uses Frank-Wolfe algorithm to compute Wardrop User Equilibrium and
compares system costs before and after capacity improvements.

Theory:
- BPR Function: t = t0 * (1 + alpha * (v/c)^beta)
  where t = travel time, t0 = free flow time, v = volume, c = capacity
  
- Wardrop User Equilibrium: All used paths have equal travel time
  
- Braess's Paradox: Adding capacity can increase total system travel time
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import networkx as nx
import numpy as np

from app.config import get_config


@dataclass
class ParadoxResult:
    """Result of Braess's paradox analysis."""
    
    improvement_link_id: int
    baseline_system_cost: float    # Total travel time before
    improved_system_cost: float    # Total travel time after
    system_cost_delta_pct: float   # Percentage change
    paradox_risk: float            # Normalized risk score 0-1
    recommendation: str            # ABORT, CAUTION, PROCEED
    iterations: int                # Frank-Wolfe iterations
    

def bpr_cost(
    t0: float,
    volume: float,
    capacity: float,
    alpha: float = 0.15,
    beta: float = 4.0,
) -> float:
    """
    Bureau of Public Roads (BPR) volume-delay function.
    
    t = t0 * (1 + alpha * (v/c)^beta)
    
    Args:
        t0: Free-flow travel time
        volume: Current traffic volume (vehicles/hr)
        capacity: Road capacity (vehicles/hr)
        alpha: BPR alpha parameter (default 0.15)
        beta: BPR beta parameter (default 4.0)
    
    Returns:
        Travel time with congestion
    """
    if capacity <= 0:
        return t0 * 1000  # Very high cost for zero capacity
    
    ratio = volume / capacity
    return t0 * (1 + alpha * (ratio ** beta))


def bpr_cost_derivative(
    t0: float,
    volume: float,
    capacity: float,
    alpha: float = 0.15,
    beta: float = 4.0,
) -> float:
    """
    Derivative of BPR function with respect to volume.
    
    dt/dv = t0 * alpha * beta * (v/c)^(beta-1) / c
    
    Args:
        t0: Free-flow travel time
        volume: Current traffic volume
        capacity: Road capacity
        alpha: BPR alpha parameter
        beta: BPR beta parameter
    
    Returns:
        Derivative of travel time with respect to volume
    """
    if capacity <= 0:
        return 1000
    
    ratio = volume / capacity
    if ratio <= 0:
        return 0
    
    return t0 * alpha * beta * (ratio ** (beta - 1)) / capacity


class BraessDetector:
    """
    Detects Braess's paradox using traffic equilibrium analysis.
    
    Uses Frank-Wolfe algorithm to compute user equilibrium and
    compare system costs before and after capacity improvements.
    """
    
    def __init__(
        self,
        alpha: float = 0.15,
        beta: float = 4.0,
        max_iterations: int = 50,
        gap_threshold: float = 0.01,
    ):
        """
        Initialize detector with parameters.
        
        Args:
            alpha: BPR alpha parameter
            beta: BPR beta parameter  
            max_iterations: Maximum Frank-Wolfe iterations
            gap_threshold: Convergence threshold for relative gap
        """
        config = get_config()
        self.alpha = alpha or config.bpr_alpha
        self.beta = beta or config.bpr_beta
        self.max_iterations = max_iterations or config.frank_wolfe_max_iterations
        self.gap_threshold = gap_threshold or config.frank_wolfe_gap_threshold
    
    def build_graph_from_links(
        self,
        links: List[dict],
        junctions: List[dict],
    ) -> nx.DiGraph:
        """
        Build NetworkX graph from corridor data.
        
        Args:
            links: List of link dictionaries with:
                   id, from_junction_id, to_junction_id, length_m, 
                   capacity_vph, free_flow_speed, lane_count
            junctions: List of junction dictionaries with:
                       id, junction_type
        
        Returns:
            Directed graph with traffic attributes
        """
        G = nx.DiGraph()
        
        # Add nodes (junctions)
        for j in junctions:
            G.add_node(
                j["id"],
                junction_type=j.get("junction_type", "unknown"),
            )
        
        # Add edges (links)
        for link in links:
            from_node = link["from_junction_id"]
            to_node = link["to_junction_id"]
            
            # Calculate free-flow travel time (minutes)
            length_m = float(link.get("length_m") or 500)
            length_km = length_m / 1000
            speed = float(link.get("free_flow_speed") or 40)  # km/hr
            t0 = (length_km / speed) * 60  # minutes
            
            # Get capacity
            capacity = float(link.get("capacity_vph") or 1800)
            
            G.add_edge(
                from_node,
                to_node,
                link_id=link["id"],
                length_m=length_m,
                capacity=capacity,
                free_flow_time=t0,
                flow=0,  # Initialize flow to zero
            )
        
        return G
    
    def _compute_edge_costs(
        self,
        G: nx.DiGraph,
    ) -> Dict[Tuple[int, int], float]:
        """
        Compute current travel costs for all edges.
        
        Args:
            G: Network graph with flows
        
        Returns:
            Dictionary mapping (u, v) to travel time
        """
        costs = {}
        for u, v, data in G.edges(data=True):
            t0 = data["free_flow_time"]
            flow = data.get("flow", 0)
            capacity = data["capacity"]
            
            cost = bpr_cost(t0, flow, capacity, self.alpha, self.beta)
            costs[(u, v)] = cost
        
        return costs
    
    def _shortest_path_assignment(
        self,
        G: nx.DiGraph,
        demands: Dict[Tuple[int, int], float],
    ) -> Dict[Tuple[int, int], float]:
        """
        All-or-nothing assignment using shortest paths.
        
        Args:
            G: Network graph
            demands: Dict mapping (origin, destination) to demand
        
        Returns:
            Dict mapping edges to assigned flow
        """
        edge_flows = {(u, v): 0.0 for u, v in G.edges()}
        
        # Set current travel times as edge weights
        for u, v, data in G.edges(data=True):
            t0 = data["free_flow_time"]
            flow = data.get("flow", 0)
            capacity = data["capacity"]
            data["weight"] = bpr_cost(t0, flow, capacity, self.alpha, self.beta)
        
        for (origin, dest), demand in demands.items():
            if origin not in G or dest not in G:
                continue
            
            try:
                path = nx.shortest_path(G, origin, dest, weight="weight")
                
                # Assign demand to all edges in path
                for i in range(len(path) - 1):
                    u, v = path[i], path[i + 1]
                    edge_flows[(u, v)] += demand
                    
            except nx.NetworkXNoPath:
                # No path exists
                continue
        
        return edge_flows
    
    def _line_search(
        self,
        G: nx.DiGraph,
        current_flows: Dict[Tuple[int, int], float],
        target_flows: Dict[Tuple[int, int], float],
    ) -> float:
        """
        Optimal step size via bisection method.
        
        Finds lambda that minimizes total system cost for:
        new_flow = current + lambda * (target - current)
        
        Args:
            G: Network graph
            current_flows: Current edge flows
            target_flows: Target flows from shortest path assignment
        
        Returns:
            Optimal step size (0-1)
        """
        def system_cost_at_lambda(lam: float) -> float:
            total = 0
            for (u, v), data in [(e, G.edges[e]) for e in G.edges()]:
                current = current_flows.get((u, v), 0)
                target = target_flows.get((u, v), 0)
                flow = current + lam * (target - current)
                
                t0 = data["free_flow_time"]
                capacity = data["capacity"]
                cost = bpr_cost(t0, flow, capacity, self.alpha, self.beta)
                total += flow * cost
            
            return total
        
        # Simple bisection search
        best_lambda = 0
        best_cost = system_cost_at_lambda(0)
        
        for lam in np.linspace(0, 1, 21):
            cost = system_cost_at_lambda(lam)
            if cost < best_cost:
                best_cost = cost
                best_lambda = lam
        
        return best_lambda
    
    def _calculate_relative_gap(
        self,
        G: nx.DiGraph,
        demands: Dict[Tuple[int, int], float],
    ) -> float:
        """
        Calculate relative gap for convergence check.
        
        Gap = (Current Cost - Shortest Path Cost) / Current Cost
        
        Args:
            G: Network graph with current flows
            demands: OD demands
        
        Returns:
            Relative gap (0 = equilibrium)
        """
        # Calculate current system cost
        current_cost = 0
        for u, v, data in G.edges(data=True):
            flow = data.get("flow", 0)
            t0 = data["free_flow_time"]
            capacity = data["capacity"]
            cost = bpr_cost(t0, flow, capacity, self.alpha, self.beta)
            current_cost += flow * cost
        
        if current_cost == 0:
            return 0
        
        # Calculate cost if all demand uses shortest paths
        shortest_cost = 0
        for (origin, dest), demand in demands.items():
            if origin not in G or dest not in G:
                continue
            try:
                path_length = nx.shortest_path_length(G, origin, dest, weight="weight")
                shortest_cost += demand * path_length
            except nx.NetworkXNoPath:
                continue
        
        gap = (current_cost - shortest_cost) / current_cost
        return max(0, gap)
    
    def frank_wolfe(
        self,
        G: nx.DiGraph,
        demands: Dict[Tuple[int, int], float],
    ) -> Tuple[Dict[Tuple[int, int], float], int]:
        """
        Frank-Wolfe algorithm for user equilibrium.
        
        Iteratively assigns traffic and moves toward equilibrium.
        
        Args:
            G: Network graph
            demands: Dict mapping (origin, destination) to demand (vph)
        
        Returns:
            Tuple of (equilibrium flows, iterations used)
        """
        # Initialize with all-or-nothing assignment
        flows = self._shortest_path_assignment(G, demands)
        
        # Update graph with initial flows
        for (u, v), flow in flows.items():
            G.edges[u, v]["flow"] = flow
        
        for iteration in range(self.max_iterations):
            # Update edge weights based on current flows
            for u, v, data in G.edges(data=True):
                t0 = data["free_flow_time"]
                flow = data.get("flow", 0)
                capacity = data["capacity"]
                data["weight"] = bpr_cost(t0, flow, capacity, self.alpha, self.beta)
            
            # Find shortest path flows (all-or-nothing)
            target_flows = self._shortest_path_assignment(G, demands)
            
            # Line search for optimal step size
            step = self._line_search(G, flows, target_flows)
            
            # Update flows
            for edge in flows:
                flows[edge] = flows[edge] + step * (target_flows[edge] - flows[edge])
                G.edges[edge]["flow"] = flows[edge]
            
            # Check convergence
            gap = self._calculate_relative_gap(G, demands)
            if gap < self.gap_threshold:
                return flows, iteration + 1
        
        return flows, self.max_iterations
    
    def calculate_system_cost(
        self,
        G: nx.DiGraph,
    ) -> float:
        """
        Calculate total system travel time.
        
        Args:
            G: Network graph with flows
        
        Returns:
            Total system cost (vehicle-minutes)
        """
        total = 0
        for u, v, data in G.edges(data=True):
            flow = data.get("flow", 0)
            t0 = data["free_flow_time"]
            capacity = data["capacity"]
            cost = bpr_cost(t0, flow, capacity, self.alpha, self.beta)
            total += flow * cost
        
        return total
    
    def detect_paradox(
        self,
        links: List[dict],
        junctions: List[dict],
        demands: Dict[Tuple[int, int], float],
        improvement_link_id: int,
        capacity_increase: float = 1.5,
    ) -> ParadoxResult:
        """
        Detect Braess's paradox for a proposed improvement.
        
        Args:
            links: Corridor links
            junctions: Corridor junctions
            demands: OD demand matrix
            improvement_link_id: Link to improve
            capacity_increase: Capacity multiplier (1.5 = 50% increase)
        
        Returns:
            ParadoxResult with analysis
        """
        capacity_increase = float(capacity_increase)

        # Build baseline graph
        G_baseline = self.build_graph_from_links(links, junctions)
        
        # Calculate baseline equilibrium
        flows_baseline, iter_baseline = self.frank_wolfe(G_baseline, demands)
        baseline_cost = self.calculate_system_cost(G_baseline)
        
        # Build improved graph (increase capacity of target link)
        G_improved = self.build_graph_from_links(links, junctions)
        
        # Find and modify the improvement link
        for u, v, data in G_improved.edges(data=True):
            if data.get("link_id") == improvement_link_id:
                data["capacity"] *= capacity_increase
                break
        
        # Calculate improved equilibrium
        flows_improved, iter_improved = self.frank_wolfe(G_improved, demands)
        improved_cost = self.calculate_system_cost(G_improved)
        
        # Calculate paradox metrics
        if baseline_cost > 0:
            delta_pct = ((improved_cost - baseline_cost) / baseline_cost) * 100
        else:
            delta_pct = 0
        
        # Normalize to 0-1 risk score
        # Positive delta = paradox (worse after improvement)
        paradox_risk = max(0, min(1, delta_pct / 20))  # Cap at 20% worse
        
        # Recommendation
        if paradox_risk > 0.7:
            recommendation = "ABORT"
        elif paradox_risk > 0.3:
            recommendation = "CAUTION"
        else:
            recommendation = "PROCEED"
        
        return ParadoxResult(
            improvement_link_id=improvement_link_id,
            baseline_system_cost=baseline_cost,
            improved_system_cost=improved_cost,
            system_cost_delta_pct=delta_pct,
            paradox_risk=paradox_risk,
            recommendation=recommendation,
            iterations=iter_baseline + iter_improved,
        )
