"""
Tests for SUMO Metrics Extractor

Sprint 4 Task S4-T5: Verify metrics extraction from SUMO outputs.
"""

import os
import pytest
import tempfile

from app.sumo.metrics_extractor import (
    MetricsExtractor,
    TripMetrics,
    EdgeMetrics,
    SimulationMetrics,
    MetricType,
)


class TestTripMetrics:
    """Tests for TripMetrics dataclass."""

    def test_create_trip_metrics(self):
        """Should create trip metrics."""
        trip = TripMetrics(
            trip_id="trip_1",
            vehicle_type="car",
            depart_time=0.0,
            arrival_time=300.0,
            duration_sec=300.0,
            route_length_m=5000.0,
            waiting_time_sec=30.0,
            time_loss_sec=45.0,
            avg_speed_mps=16.67,
        )
        assert trip.trip_id == "trip_1"
        assert trip.duration_sec == 300.0


class TestTripinfoExtraction:
    """Tests for tripinfo.xml parsing."""

    def test_extract_tripinfo(self):
        """Should extract metrics from tripinfo."""
        extractor = MetricsExtractor()
        
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
        <tripinfos>
            <tripinfo id="trip_1" depart="0.00" arrival="300.00" 
                duration="300.00" routeLength="5000.00" 
                waitingTime="30.00" timeLoss="45.00" vType="car"/>
            <tripinfo id="trip_2" depart="10.00" arrival="350.00" 
                duration="340.00" routeLength="6000.00" 
                waitingTime="50.00" timeLoss="60.00" vType="car"/>
        </tripinfos>
        """
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(xml_content)
            tripinfo_path = f.name
        
        try:
            trips, aggregates = extractor.extract_from_tripinfo(tripinfo_path)
            
            assert len(trips) == 2
            assert aggregates["total_trips"] == 2
            assert aggregates["total_duration"] == 640.0
            assert aggregates["total_waiting"] == 80.0
            
        finally:
            os.unlink(tripinfo_path)

    def test_extract_missing_file(self):
        """Should handle missing file gracefully."""
        extractor = MetricsExtractor()
        
        trips, aggregates = extractor.extract_from_tripinfo("nonexistent.xml")
        
        assert len(trips) == 0
        assert aggregates["total_trips"] == 0


class TestQueueExtraction:
    """Tests for queue.xml parsing."""

    def test_extract_queue_data(self):
        """Should extract queue lengths from queue file."""
        extractor = MetricsExtractor()
        
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
        <queue-export>
            <data timestep="0.00">
                <lane id="e1_0" queueing_length="10.5"/>
                <lane id="e1_0" queueing_length="15.2"/>
            </data>
            <data timestep="60.00">
                <lane id="e1_0" queueing_length="20.0"/>
            </data>
        </queue-export>
        """
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(xml_content)
            queue_path = f.name
        
        try:
            queues = extractor.extract_from_queue(queue_path)
            
            assert "e1_0" in queues
            assert len(queues["e1_0"]) == 3
            
        finally:
            os.unlink(queue_path)


class TestSimulationMetrics:
    """Tests for aggregate simulation metrics."""

    def test_calculate_simulation_metrics(self):
        """Should calculate comprehensive metrics."""
        extractor = MetricsExtractor()
        
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
        <tripinfos>
            <tripinfo id="trip_1" depart="0.00" arrival="300.00" 
                duration="300.00" routeLength="5000.00" 
                waitingTime="30.00" timeLoss="45.00" vType="car"/>
            <tripinfo id="trip_2" depart="10.00" arrival="350.00" 
                duration="340.00" routeLength="6000.00" 
                waitingTime="50.00" timeLoss="60.00" vType="car"/>
        </tripinfos>
        """
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(xml_content)
            tripinfo_path = f.name
        
        try:
            metrics = extractor.calculate_simulation_metrics(tripinfo_path)
            
            assert metrics.total_trips == 2
            assert metrics.completed_trips == 2
            assert metrics.avg_trip_duration_sec == 320.0
            assert metrics.avg_waiting_time_sec == 40.0
            assert metrics.total_vehicle_km == 11.0  # 5+6 km
            
        finally:
            os.unlink(tripinfo_path)


class TestCongestionIndex:
    """Tests for congestion index calculation."""

    def test_low_congestion(self):
        """Low time loss should give low congestion index."""
        extractor = MetricsExtractor()
        
        trips = [
            TripMetrics("t1", "car", 0, 100, 100, 1000, 5, 5, 10),
            TripMetrics("t2", "car", 0, 100, 100, 1000, 5, 5, 10),
        ]
        
        index = extractor._calculate_congestion_index(trips)
        
        # time_loss / duration = 10/200 = 0.05
        assert index < 0.2

    def test_high_congestion(self):
        """High time loss should give high congestion index."""
        extractor = MetricsExtractor()
        
        trips = [
            TripMetrics("t1", "car", 0, 100, 100, 1000, 50, 80, 10),
        ]
        
        index = extractor._calculate_congestion_index(trips)
        
        # time_loss / duration = 80/100 = 0.8
        assert index >= 0.7


class TestLOSGrade:
    """Tests for Level of Service grading."""

    def test_los_a(self):
        """Low congestion should be LOS A."""
        extractor = MetricsExtractor()
        grade = extractor._get_los_grade(0.2)
        assert grade == "A"

    def test_los_f(self):
        """High congestion should be LOS F."""
        extractor = MetricsExtractor()
        grade = extractor._get_los_grade(1.0)
        assert grade == "F"


class TestScenarioComparison:
    """Tests for scenario comparison."""

    def test_compare_scenarios(self):
        """Should calculate improvement metrics."""
        extractor = MetricsExtractor()
        
        # Baseline: high congestion
        baseline_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <tripinfos>
            <tripinfo id="t1" depart="0" arrival="400" 
                duration="400" routeLength="4000" 
                waitingTime="100" timeLoss="150" vType="car"/>
        </tripinfos>
        """
        
        # Scenario: improved
        scenario_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <tripinfos>
            <tripinfo id="t1" depart="0" arrival="280" 
                duration="280" routeLength="4000" 
                waitingTime="30" timeLoss="40" vType="car"/>
        </tripinfos>
        """
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(baseline_xml)
            baseline_path = f.name
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(scenario_xml)
            scenario_path = f.name
        
        try:
            comparison = extractor.compare_scenarios(baseline_path, scenario_path)
            
            # Duration should decrease (negative change)
            assert comparison["duration_change_pct"] < 0
            # Waiting should decrease
            assert comparison["waiting_change_pct"] < 0
            # Should be marked as improvement
            assert comparison["improvement"] is True
            
        finally:
            os.unlink(baseline_path)
            os.unlink(scenario_path)
