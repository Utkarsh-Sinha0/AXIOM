"""
AXIOM Urban V3.0 - HCM Queue Length Model

Sprint 3 Task S3-T1: Queue length calculation using Highway Capacity Manual methods.
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class QueueingModel(str, Enum):
    """Queueing theory model type."""
    
    D_D_1 = "d/d/1"  # Deterministic arrival and service
    M_D_1 = "m/d/1"  # Random arrival, deterministic service
    M_M_1 = "m/m/1"  # Random arrival and service


@dataclass
class QueueParameters:
    """Input parameters for queue calculation."""
    
    arrival_rate_vph: float  # Vehicles per hour arriving
    service_rate_vph: float  # Vehicles per hour that can be served
    red_time_sec: float      # Red signal time in seconds
    cycle_time_sec: float    # Total cycle time in seconds
    num_lanes: int = 1       # Number of lanes
    avg_vehicle_length_m: float = 6.0  # Average vehicle length (m)
    

@dataclass
class QueueResult:
    """Result of queue calculation."""
    
    avg_queue_length_veh: float      # Average queue (vehicles)
    max_queue_length_veh: float      # Maximum queue (vehicles)
    avg_queue_length_m: float        # Average queue (meters)
    max_queue_length_m: float        # Maximum queue (meters)
    avg_delay_sec: float             # Average control delay
    v_c_ratio: float                 # Volume-to-capacity ratio
    spillback_risk: bool             # True if queue may block upstream
    los_grade: str                   # Level of Service (A-F)
    model_used: QueueingModel


class QueueModel:
    """
    HCM-based queue length calculator.
    
    Implements deterministic and stochastic queuing models
    for signalized and unsignalized intersections.
    """
    
    # LOS thresholds (HCM 2010 control delay thresholds for signalized)
    LOS_THRESHOLDS = [
        (10, "A"),
        (20, "B"),
        (35, "C"),
        (55, "D"),
        (80, "E"),
        (float("inf"), "F"),
    ]
    
    def __init__(self, spillback_threshold_m: float = 150.0):
        """
        Initialize queue model.
        
        Args:
            spillback_threshold_m: Queue length threshold for spillback warning
        """
        self.spillback_threshold_m = spillback_threshold_m
    
    def calculate_queue(
        self,
        params: QueueParameters,
        model: QueueingModel = QueueingModel.D_D_1,
    ) -> QueueResult:
        """
        Calculate queue length and delay.
        
        Args:
            params: Queue calculation parameters
            model: Queueing model to use
            
        Returns:
            QueueResult with queue metrics
        """
        if model == QueueingModel.D_D_1:
            return self._calculate_dd1(params)
        elif model == QueueingModel.M_D_1:
            return self._calculate_md1(params)
        else:
            return self._calculate_mm1(params)
    
    def _calculate_dd1(self, params: QueueParameters) -> QueueResult:
        """
        D/D/1 deterministic queue model.
        
        Used for under-saturated conditions with uniform arrivals.
        """
        # Calculate effective green ratio
        g_ratio = 1 - (params.red_time_sec / params.cycle_time_sec)
        
        # Capacity per lane
        saturation_flow = 1800  # vph per lane (HCM default)
        capacity = saturation_flow * g_ratio * params.num_lanes
        
        # V/C ratio
        v_c = params.arrival_rate_vph / max(capacity, 1)
        
        # Maximum queue occurs at end of red
        # Arrival rate during red builds queue
        red_arrivals = (params.arrival_rate_vph / 3600) * params.red_time_sec
        max_queue = red_arrivals * params.num_lanes
        
        # Average queue (assuming uniform discharge)
        avg_queue = max_queue / 2
        
        # Control delay (HCM formula for undersaturated)
        d1 = self._uniform_delay(params, g_ratio)
        d2 = self._incremental_delay(v_c, capacity)
        total_delay = d1 + d2
        
        los = self._get_los(total_delay)
        
        return QueueResult(
            avg_queue_length_veh=avg_queue,
            max_queue_length_veh=max_queue,
            avg_queue_length_m=avg_queue * params.avg_vehicle_length_m,
            max_queue_length_m=max_queue * params.avg_vehicle_length_m,
            avg_delay_sec=total_delay,
            v_c_ratio=min(v_c, 2.0),
            spillback_risk=max_queue * params.avg_vehicle_length_m > self.spillback_threshold_m,
            los_grade=los,
            model_used=QueueingModel.D_D_1,
        )
    
    def _calculate_md1(self, params: QueueParameters) -> QueueResult:
        """
        M/D/1 stochastic queue model.
        
        Accounts for random arrivals (Poisson process).
        """
        g_ratio = 1 - (params.red_time_sec / params.cycle_time_sec)
        saturation_flow = 1800 * params.num_lanes
        capacity = saturation_flow * g_ratio
        
        # Traffic intensity (rho)
        rho = params.arrival_rate_vph / max(capacity, 1)
        
        if rho >= 1.0:
            # Oversaturated - use overflow queue formula
            return self._calculate_oversaturated(params, rho, capacity)
        
        # M/D/1 average queue length (Pollaczek-Khinchine)
        # For M/D/1: L_q = rho^2 / (2 * (1 - rho))
        avg_queue = (rho ** 2) / (2 * (1 - rho))
        
        # Maximum queue with randomness (95th percentile approximation)
        max_queue = avg_queue + 2 * math.sqrt(avg_queue) if avg_queue > 0 else 0
        
        # Add signal queue component
        red_arrivals = (params.arrival_rate_vph / 3600) * params.red_time_sec
        avg_queue += red_arrivals / 2
        max_queue += red_arrivals
        
        # Control delay
        d1 = self._uniform_delay(params, g_ratio)
        d2 = self._incremental_delay(rho, capacity)
        total_delay = d1 + d2
        
        los = self._get_los(total_delay)
        
        return QueueResult(
            avg_queue_length_veh=avg_queue,
            max_queue_length_veh=max_queue,
            avg_queue_length_m=avg_queue * params.avg_vehicle_length_m,
            max_queue_length_m=max_queue * params.avg_vehicle_length_m,
            avg_delay_sec=total_delay,
            v_c_ratio=rho,
            spillback_risk=max_queue * params.avg_vehicle_length_m > self.spillback_threshold_m,
            los_grade=los,
            model_used=QueueingModel.M_D_1,
        )
    
    def _calculate_mm1(self, params: QueueParameters) -> QueueResult:
        """
        M/M/1 stochastic queue model.
        
        Random arrivals and random service times.
        """
        g_ratio = 1 - (params.red_time_sec / params.cycle_time_sec)
        saturation_flow = 1800 * params.num_lanes
        capacity = saturation_flow * g_ratio
        
        rho = params.arrival_rate_vph / max(capacity, 1)
        
        if rho >= 1.0:
            return self._calculate_oversaturated(params, rho, capacity)
        
        # M/M/1 average queue length: L_q = rho^2 / (1 - rho)
        avg_queue = (rho ** 2) / (1 - rho)
        
        # 95th percentile max queue
        max_queue = avg_queue + 2.5 * math.sqrt(avg_queue) if avg_queue > 0 else 0
        
        # Add signal component
        red_arrivals = (params.arrival_rate_vph / 3600) * params.red_time_sec
        avg_queue += red_arrivals / 2
        max_queue += red_arrivals
        
        # Delay with variability
        d1 = self._uniform_delay(params, g_ratio)
        d2 = self._incremental_delay(rho, capacity) * 1.2  # Higher variability
        total_delay = d1 + d2
        
        los = self._get_los(total_delay)
        
        return QueueResult(
            avg_queue_length_veh=avg_queue,
            max_queue_length_veh=max_queue,
            avg_queue_length_m=avg_queue * params.avg_vehicle_length_m,
            max_queue_length_m=max_queue * params.avg_vehicle_length_m,
            avg_delay_sec=total_delay,
            v_c_ratio=rho,
            spillback_risk=max_queue * params.avg_vehicle_length_m > self.spillback_threshold_m,
            los_grade=los,
            model_used=QueueingModel.M_M_1,
        )
    
    def _calculate_oversaturated(
        self,
        params: QueueParameters,
        rho: float,
        capacity: float,
    ) -> QueueResult:
        """Calculate queue for oversaturated (v/c > 1) conditions."""
        # Queue grows continuously
        overflow_rate = params.arrival_rate_vph - capacity
        
        # Queue after one cycle
        cycle_hours = params.cycle_time_sec / 3600
        queue_per_cycle = overflow_rate * cycle_hours
        
        # Assume analysis period of 15 minutes (HCM standard)
        analysis_periods = 15 * 60 / params.cycle_time_sec
        max_queue = queue_per_cycle * analysis_periods
        avg_queue = max_queue / 2
        
        # Very high delay in oversaturated
        # HCM overflow delay formula
        d3 = 900 * 0.25 * (
            (rho - 1) + math.sqrt((rho - 1) ** 2 + 8 * 0.5 * rho / (capacity * 0.25))
        )
        
        return QueueResult(
            avg_queue_length_veh=avg_queue,
            max_queue_length_veh=max_queue,
            avg_queue_length_m=avg_queue * params.avg_vehicle_length_m,
            max_queue_length_m=max_queue * params.avg_vehicle_length_m,
            avg_delay_sec=min(d3, 300),  # Cap at 5 minutes
            v_c_ratio=rho,
            spillback_risk=True,
            los_grade="F",
            model_used=QueueingModel.M_D_1,
        )
    
    def _uniform_delay(self, params: QueueParameters, g_ratio: float) -> float:
        """
        HCM uniform delay formula (d1).
        
        d1 = 0.5 * C * (1 - g/C)^2 / (1 - min(1, X) * g/C)
        """
        C = params.cycle_time_sec
        g = C - params.red_time_sec
        
        numerator = 0.5 * C * ((1 - g / C) ** 2)
        
        # Get v/c for this calculation
        capacity = 1800 * g_ratio * params.num_lanes
        X = min(1.0, params.arrival_rate_vph / max(capacity, 1))
        
        denominator = 1 - X * (g / C)
        
        if denominator <= 0:
            return params.red_time_sec / 2  # Fallback
        
        return numerator / denominator
    
    def _incremental_delay(self, v_c: float, capacity: float) -> float:
        """
        HCM incremental delay formula (d2).
        
        Accounts for random arrivals.
        """
        T = 0.25  # Analysis period (hours)
        k = 0.5   # Incremental delay factor
        I = 1.0   # Upstream filtering factor
        
        term = (v_c - 1) + math.sqrt((v_c - 1) ** 2 + (8 * k * I * v_c) / (capacity * T))
        
        return 900 * T * term
    
    def _get_los(self, delay_sec: float) -> str:
        """Get LOS grade from control delay."""
        for threshold, grade in self.LOS_THRESHOLDS:
            if delay_sec <= threshold:
                return grade
        return "F"
    
    def detect_spillback(
        self,
        queue_result: QueueResult,
        available_storage_m: float,
    ) -> dict:
        """
        Detect if queue will spill back to upstream intersection.
        
        Args:
            queue_result: Result from queue calculation
            available_storage_m: Distance to upstream intersection
            
        Returns:
            Dict with spillback analysis
        """
        max_queue_m = queue_result.max_queue_length_m
        
        return {
            "spillback_occurs": max_queue_m > available_storage_m,
            "overflow_m": max(0, max_queue_m - available_storage_m),
            "storage_utilization_pct": (max_queue_m / available_storage_m) * 100 if available_storage_m > 0 else 100,
            "severity": self._spillback_severity(max_queue_m, available_storage_m),
        }
    
    def _spillback_severity(self, queue_m: float, storage_m: float) -> str:
        """Classify spillback severity."""
        if storage_m <= 0:
            return "critical"
        
        ratio = queue_m / storage_m
        if ratio < 0.8:
            return "none"
        elif ratio < 1.0:
            return "warning"
        elif ratio < 1.5:
            return "moderate"
        else:
            return "critical"
