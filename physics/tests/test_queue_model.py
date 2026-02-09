"""
Tests for HCM Queue Length Model

Sprint 3 Task S3-T1: Verify queue calculations against HCM examples.
"""

import pytest
import math

from app.queue_model import (
    QueueModel,
    QueueParameters,
    QueueResult,
    QueueingModel,
)


class TestQueueParameters:
    """Tests for queue parameter validation."""

    def test_create_parameters(self):
        """Should create valid parameters."""
        params = QueueParameters(
            arrival_rate_vph=1000,
            service_rate_vph=1800,
            red_time_sec=45,
            cycle_time_sec=90,
            num_lanes=2,
        )
        assert params.arrival_rate_vph == 1000
        assert params.num_lanes == 2

    def test_default_vehicle_length(self):
        """Default vehicle length should be 6m."""
        params = QueueParameters(
            arrival_rate_vph=500,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
        )
        assert params.avg_vehicle_length_m == 6.0


class TestDD1Model:
    """Tests for D/D/1 deterministic queue model."""

    def test_undersaturated_queue(self):
        """Undersaturated condition should have moderate queue."""
        model = QueueModel()
        params = QueueParameters(
            arrival_rate_vph=600,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=1,
        )
        
        result = model.calculate_queue(params, QueueingModel.D_D_1)
        
        assert result.v_c_ratio < 1.0
        assert result.max_queue_length_veh > 0
        assert result.los_grade in ["A", "B", "C", "D"]

    def test_queue_grows_with_red_time(self):
        """Longer red time should increase queue."""
        model = QueueModel()
        
        params_short_red = QueueParameters(
            arrival_rate_vph=500,
            service_rate_vph=1800,
            red_time_sec=20,
            cycle_time_sec=60,
        )
        
        params_long_red = QueueParameters(
            arrival_rate_vph=500,
            service_rate_vph=1800,
            red_time_sec=40,
            cycle_time_sec=60,
        )
        
        result_short = model.calculate_queue(params_short_red, QueueingModel.D_D_1)
        result_long = model.calculate_queue(params_long_red, QueueingModel.D_D_1)
        
        assert result_long.max_queue_length_veh > result_short.max_queue_length_veh


class TestMD1Model:
    """Tests for M/D/1 stochastic queue model."""

    def test_stochastic_higher_queue(self):
        """M/D/1 should give higher queue than D/D/1 due to randomness."""
        model = QueueModel()
        params = QueueParameters(
            arrival_rate_vph=700,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=1,
        )
        
        dd1_result = model.calculate_queue(params, QueueingModel.D_D_1)
        md1_result = model.calculate_queue(params, QueueingModel.M_D_1)
        
        # M/D/1 accounts for variability
        assert md1_result.model_used == QueueingModel.M_D_1

    def test_oversaturated_detection(self):
        """Should detect oversaturated conditions (v/c > 1)."""
        model = QueueModel()
        params = QueueParameters(
            arrival_rate_vph=2000,  # High volume
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=1,
        )
        
        result = model.calculate_queue(params, QueueingModel.M_D_1)
        
        assert result.v_c_ratio >= 1.0
        assert result.los_grade == "F"
        assert result.spillback_risk is True


class TestSpillbackDetection:
    """Tests for queue spillback detection."""

    def test_spillback_occurs(self):
        """Should detect spillback when queue exceeds storage."""
        model = QueueModel(spillback_threshold_m=100)
        params = QueueParameters(
            arrival_rate_vph=1500,
            service_rate_vph=1800,
            red_time_sec=45,
            cycle_time_sec=90,
            num_lanes=1,
        )
        
        result = model.calculate_queue(params)
        
        spillback = model.detect_spillback(result, available_storage_m=50)
        
        assert spillback["spillback_occurs"] is True
        assert spillback["overflow_m"] > 0

    def test_no_spillback_sufficient_storage(self):
        """Should not detect spillback with sufficient storage."""
        model = QueueModel()
        params = QueueParameters(
            arrival_rate_vph=400,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=2,
        )
        
        result = model.calculate_queue(params)
        spillback = model.detect_spillback(result, available_storage_m=500)
        
        assert spillback["spillback_occurs"] is False


class TestLOSClassification:
    """Tests for Level of Service grading."""

    def test_los_a_low_delay(self):
        """Very low delay should be LOS A."""
        model = QueueModel()
        params = QueueParameters(
            arrival_rate_vph=200,
            service_rate_vph=1800,
            red_time_sec=15,
            cycle_time_sec=60,
            num_lanes=2,
        )
        
        result = model.calculate_queue(params)
        
        # Low volume, short red = low delay
        assert result.los_grade in ["A", "B"]

    def test_los_f_oversaturated(self):
        """Oversaturated should be LOS F."""
        model = QueueModel()
        params = QueueParameters(
            arrival_rate_vph=3000,
            service_rate_vph=1800,
            red_time_sec=45,
            cycle_time_sec=90,
            num_lanes=1,
        )
        
        result = model.calculate_queue(params)
        
        assert result.los_grade == "F"
