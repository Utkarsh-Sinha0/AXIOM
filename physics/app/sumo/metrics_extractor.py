"""
AXIOM Urban V3.0 - SUMO Metrics Extractor

Sprint 4 Task S4-T5: Extract metrics from SUMO output files.
"""

import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class MetricType(str, Enum):
    """Types of metrics that can be extracted."""
    
    DELAY = "delay"
    QUEUE_LENGTH = "queue_length"
    THROUGHPUT = "throughput"
    SPEED = "speed"
    TRAVEL_TIME = "travel_time"
    DENSITY = "density"
    EMISSION = "emission"


@dataclass
class TripMetrics:
    """Metrics for a single trip."""
    
    trip_id: str
    vehicle_type: str
    depart_time: float
    arrival_time: float
    duration_sec: float
    route_length_m: float
    waiting_time_sec: float
    time_loss_sec: float
    avg_speed_mps: float


@dataclass
class EdgeMetrics:
    """Metrics for a road edge."""
    
    edge_id: str
    mean_speed_mps: float
    density_veh_per_km: float
    occupancy_pct: float
    waiting_time_sec: float
    travel_time_sec: float
    departed: int
    arrived: int


@dataclass
class JunctionMetrics:
    """Metrics for a junction."""
    
    junction_id: str
    total_delay_sec: float
    avg_queue_length: float
    max_queue_length: float
    throughput_vph: int
    waiting_vehicles: int


@dataclass
class SimulationMetrics:
    """Aggregate simulation metrics."""
    
    # Trip statistics
    total_trips: int
    completed_trips: int
    avg_trip_duration_sec: float
    avg_waiting_time_sec: float
    avg_time_loss_sec: float
    avg_speed_mps: float
    
    # Network statistics
    total_vehicle_km: float
    total_vehicle_hours: float
    
    # Congestion indicators
    congestion_index: float  # 0-1, higher = more congested
    los_grade: str           # A-F
    
    # Per-edge metrics
    edge_metrics: list[EdgeMetrics] = field(default_factory=list)
    
    # Per-junction metrics
    junction_metrics: list[JunctionMetrics] = field(default_factory=list)


class MetricsExtractor:
    """
    Extracts and aggregates metrics from SUMO output files.
    
    Processes tripinfo.xml, queue.xml, and other SUMO outputs
    to generate comprehensive traffic metrics.
    """
    
    # LOS thresholds (based on v/c ratio)
    LOS_THRESHOLDS = [
        (0.35, "A"),
        (0.55, "B"),
        (0.75, "C"),
        (0.85, "D"),
        (0.95, "E"),
        (1.00, "F"),
    ]
    
    def extract_from_tripinfo(
        self,
        tripinfo_file: str,
    ) -> tuple[list[TripMetrics], dict]:
        """
        Extract metrics from tripinfo.xml.
        
        Args:
            tripinfo_file: Path to tripinfo.xml
            
        Returns:
            Tuple of (trip_metrics_list, aggregate_stats)
        """
        trips = []
        aggregates = {
            "total_trips": 0,
            "total_duration": 0.0,
            "total_waiting": 0.0,
            "total_time_loss": 0.0,
            "total_distance": 0.0,
        }
        
        if not os.path.exists(tripinfo_file):
            return trips, aggregates
        
        try:
            tree = ET.parse(tripinfo_file)
            root = tree.getroot()
            
            for trip_elem in root.findall(".//tripinfo"):
                trip = TripMetrics(
                    trip_id=trip_elem.get("id", ""),
                    vehicle_type=trip_elem.get("vType", "default"),
                    depart_time=float(trip_elem.get("depart", 0)),
                    arrival_time=float(trip_elem.get("arrival", 0)),
                    duration_sec=float(trip_elem.get("duration", 0)),
                    route_length_m=float(trip_elem.get("routeLength", 0)),
                    waiting_time_sec=float(trip_elem.get("waitingTime", 0)),
                    time_loss_sec=float(trip_elem.get("timeLoss", 0)),
                    avg_speed_mps=0.0,
                )
                
                # Calculate average speed
                if trip.duration_sec > 0:
                    trip.avg_speed_mps = trip.route_length_m / trip.duration_sec
                
                trips.append(trip)
                
                # Update aggregates
                aggregates["total_trips"] += 1
                aggregates["total_duration"] += trip.duration_sec
                aggregates["total_waiting"] += trip.waiting_time_sec
                aggregates["total_time_loss"] += trip.time_loss_sec
                aggregates["total_distance"] += trip.route_length_m
                
        except Exception as e:
            pass
        
        return trips, aggregates
    
    def extract_from_queue(
        self,
        queue_file: str,
    ) -> dict[str, list[float]]:
        """
        Extract queue lengths from queue.xml.
        
        Args:
            queue_file: Path to queue.xml
            
        Returns:
            Dict mapping lane_id to list of queue lengths over time
        """
        queues = {}
        
        if not os.path.exists(queue_file):
            return queues
        
        try:
            tree = ET.parse(queue_file)
            root = tree.getroot()
            
            for data_elem in root.findall(".//data"):
                for lane_elem in data_elem.findall(".//lane"):
                    lane_id = lane_elem.get("id", "")
                    queue_length = float(lane_elem.get("queueing_length", 0))
                    
                    if lane_id not in queues:
                        queues[lane_id] = []
                    queues[lane_id].append(queue_length)
                    
        except Exception:
            pass
        
        return queues
    
    def extract_edge_metrics(
        self,
        edgedata_file: str,
    ) -> list[EdgeMetrics]:
        """
        Extract per-edge metrics from edge data output.
        
        Args:
            edgedata_file: Path to edgedata.xml
            
        Returns:
            List of EdgeMetrics
        """
        edges = []
        
        if not os.path.exists(edgedata_file):
            return edges
        
        try:
            tree = ET.parse(edgedata_file)
            root = tree.getroot()
            
            for edge_elem in root.findall(".//edge"):
                edge = EdgeMetrics(
                    edge_id=edge_elem.get("id", ""),
                    mean_speed_mps=float(edge_elem.get("speed", 0)),
                    density_veh_per_km=float(edge_elem.get("density", 0)),
                    occupancy_pct=float(edge_elem.get("occupancy", 0)) * 100,
                    waiting_time_sec=float(edge_elem.get("waitingTime", 0)),
                    travel_time_sec=float(edge_elem.get("traveltime", 0)),
                    departed=int(edge_elem.get("departed", 0)),
                    arrived=int(edge_elem.get("arrived", 0)),
                )
                edges.append(edge)
                
        except Exception:
            pass
        
        return edges
    
    def calculate_simulation_metrics(
        self,
        tripinfo_file: str,
        queue_file: Optional[str] = None,
        edgedata_file: Optional[str] = None,
    ) -> SimulationMetrics:
        """
        Calculate comprehensive simulation metrics.
        
        Args:
            tripinfo_file: Path to tripinfo.xml
            queue_file: Optional path to queue.xml
            edgedata_file: Optional path to edgedata.xml
            
        Returns:
            SimulationMetrics with all metrics
        """
        # Extract trip data
        trips, aggregates = self.extract_from_tripinfo(tripinfo_file)
        
        total_trips = aggregates["total_trips"]
        
        # Calculate averages
        if total_trips > 0:
            avg_duration = aggregates["total_duration"] / total_trips
            avg_waiting = aggregates["total_waiting"] / total_trips
            avg_time_loss = aggregates["total_time_loss"] / total_trips
            avg_speed = sum(t.avg_speed_mps for t in trips) / total_trips
        else:
            avg_duration = avg_waiting = avg_time_loss = avg_speed = 0.0
        
        # Calculate vehicle-km and vehicle-hours
        total_veh_km = aggregates["total_distance"] / 1000
        total_veh_hours = aggregates["total_duration"] / 3600
        
        # Calculate congestion index
        congestion_index = self._calculate_congestion_index(trips)
        los_grade = self._get_los_grade(congestion_index)
        
        # Extract edge metrics if available
        edge_metrics = []
        if edgedata_file:
            edge_metrics = self.extract_edge_metrics(edgedata_file)
        
        # Extract junction metrics from queue data
        junction_metrics = []
        if queue_file:
            junction_metrics = self._calculate_junction_metrics(queue_file)
        
        return SimulationMetrics(
            total_trips=total_trips,
            completed_trips=total_trips,  # All in tripinfo are completed
            avg_trip_duration_sec=avg_duration,
            avg_waiting_time_sec=avg_waiting,
            avg_time_loss_sec=avg_time_loss,
            avg_speed_mps=avg_speed,
            total_vehicle_km=total_veh_km,
            total_vehicle_hours=total_veh_hours,
            congestion_index=congestion_index,
            los_grade=los_grade,
            edge_metrics=edge_metrics,
            junction_metrics=junction_metrics,
        )
    
    def _calculate_congestion_index(self, trips: list[TripMetrics]) -> float:
        """
        Calculate congestion index from trip data.
        
        Index based on ratio of time loss to total travel time.
        """
        if not trips:
            return 0.0
        
        total_duration = sum(t.duration_sec for t in trips)
        total_time_loss = sum(t.time_loss_sec for t in trips)
        
        if total_duration <= 0:
            return 0.0
        
        # Congestion = time loss / total time
        # Capped at 1.0
        return min(total_time_loss / total_duration, 1.0)
    
    def _get_los_grade(self, congestion_index: float) -> str:
        """Get LOS grade from congestion index."""
        for threshold, grade in self.LOS_THRESHOLDS:
            if congestion_index <= threshold:
                return grade
        return "F"
    
    def _calculate_junction_metrics(
        self,
        queue_file: str,
    ) -> list[JunctionMetrics]:
        """Calculate junction-level metrics from queue data."""
        queues = self.extract_from_queue(queue_file)
        
        # Group lanes by junction (lanes named as junction:lane_index)
        junction_queues = {}
        
        for lane_id, queue_lengths in queues.items():
            # Extract junction ID from lane ID
            parts = lane_id.split("_")
            if len(parts) >= 1:
                junction_id = parts[0]
                if junction_id not in junction_queues:
                    junction_queues[junction_id] = []
                junction_queues[junction_id].extend(queue_lengths)
        
        # Calculate metrics per junction
        junctions = []
        for junction_id, all_queues in junction_queues.items():
            if not all_queues:
                continue
            
            junctions.append(JunctionMetrics(
                junction_id=junction_id,
                total_delay_sec=sum(all_queues) * 2,  # Approximate delay
                avg_queue_length=sum(all_queues) / len(all_queues),
                max_queue_length=max(all_queues),
                throughput_vph=0,  # Need additional data
                waiting_vehicles=int(sum(all_queues) / max(len(all_queues), 1)),
            ))
        
        return junctions
    
    def compare_scenarios(
        self,
        baseline_tripinfo: str,
        scenario_tripinfo: str,
    ) -> dict:
        """
        Compare two simulation scenarios.
        
        Args:
            baseline_tripinfo: Tripinfo file for baseline
            scenario_tripinfo: Tripinfo file for scenario
            
        Returns:
            Dict with comparison metrics
        """
        baseline = self.calculate_simulation_metrics(baseline_tripinfo)
        scenario = self.calculate_simulation_metrics(scenario_tripinfo)
        
        def pct_change(base: float, new: float) -> float:
            if base == 0:
                return 0.0
            return ((new - base) / base) * 100
        
        return {
            "duration_change_pct": pct_change(
                baseline.avg_trip_duration_sec,
                scenario.avg_trip_duration_sec,
            ),
            "waiting_change_pct": pct_change(
                baseline.avg_waiting_time_sec,
                scenario.avg_waiting_time_sec,
            ),
            "speed_change_pct": pct_change(
                baseline.avg_speed_mps,
                scenario.avg_speed_mps,
            ),
            "congestion_change_pct": pct_change(
                baseline.congestion_index,
                scenario.congestion_index,
            ),
            "baseline_los": baseline.los_grade,
            "scenario_los": scenario.los_grade,
            "improvement": scenario.congestion_index < baseline.congestion_index,
        }
