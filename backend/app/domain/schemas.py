from datetime import datetime
from typing import List, Optional, Dict, Literal
from pydantic import BaseModel, Field, field_validator

class TrafficVolume(BaseModel):
    """
    Traffic volume data for a specific time interval and mode.
    Follows standard Traffic Volume Count (TVC) formats.
    """
    vehicle_type: str = Field(..., description="Car, Bus, Truck, 2W, 3W, Pedestrian")
    count: int = Field(..., ge=0)
    pcu: float = Field(..., ge=0, description="Passenger Car Unit equivalent")
    interval_start: datetime
    interval_end: datetime
    direction: str = Field(..., description="Cardinal direction or 'Incoming from X'")

class PeakHourData(BaseModel):
    """Peak hour traffic summary."""
    start_time: str = Field(..., description="HH:MM format")
    end_time: str = Field(..., description="HH:MM format")
    total_pcu: float
    peak_factor: float = Field(..., description="Peak Hour Factor (PHF)")

class AccidentRecord(BaseModel):
    """
    Historical accident data record.
    Based on MoRTH / police FIR data formats.
    """
    date: datetime
    severity: Literal["Fatal", "Grievous", "Minor", "Non-Injury"]
    accident_type: str = Field(..., description="Head-on, Rear-end, Side-swipe, Pedestrian")
    involved_vehicles: List[str]
    location_lat: float
    location_lng: float
    description: Optional[str] = None
    cause_factors: List[str] = Field(default_factory=list, description="Speeding, signal violation, etc.")

class GeometricData(BaseModel):
    """
    Physical road geometry details.
    """
    arm_id: str
    number_of_lanes: int = Field(..., ge=1)
    lane_width_meters: float = Field(..., ge=2.0)
    has_footpath: bool = False
    footpath_width_meters: Optional[float] = 0.0
    island_radius_meters: Optional[float] = 0.0
    median_width_meters: Optional[float] = 0.0
    gradient_percent: float = 0.0

class SignalTiming(BaseModel):
    """Traffic signal phasing plan."""
    cycle_time_seconds: int
    phases: List[Dict[str, float]] = Field(..., description="List of phase definitions")
    is_adaptive: bool = False

class ContextFeature(BaseModel):
    """
    Nearby context features that impact traffic (amenities, constraints).
    """
    feature_type: Literal["School", "Hospital", "Mall", "Metro Station", "Religious", "Heritage", "Other"]
    name: str
    location_lat: float
    location_lng: float
    distance_meters: float
    impact_level: Literal["High", "Medium", "Low"]

class TrafficDataInput(BaseModel):
    """
    Master input schema for Engineering Grade data ingestion.
    """
    location_name: str
    location_bounds: Dict[str, float] = Field(..., description="min_lat, min_lng, max_lat, max_lng")
    
    # Core Data
    volumes: List[TrafficVolume] = []
    peak_hour: Optional[PeakHourData] = None
    accidents: List[AccidentRecord] = []
    geometry: List[GeometricData] = []
    signal_plan: Optional[SignalTiming] = None
    context_features: List[ContextFeature] = []
    
    # Metadata
    data_source_type: Literal["Verified_Survey", "Government_Records", "User_Estimate", "Hunch"]
    source_reliability_score: float = Field(..., ge=0.0, le=1.0, description="0.0 to 1.0 confidence")
    
    # Requirements
    design_standards: List[str] = Field(default=["IRC", "Indian_LHT"], description="Applicable codes")
    future_growth_percent: float = Field(default=5.0, description="Annual traffic growth rate")
    
    class Config:
        json_schema_extra = {
            "example": {
                "location_name": "Indiranagar 100ft Road Junction",
                "data_source_type": "User_Estimate",
                "source_reliability_score": 0.5,
                "volumes": [
                    {"vehicle_type": "Car", "count": 150, "pcu": 1.0, "interval_start": "2023-10-27T09:00:00", "interval_end": "2023-10-27T10:00:00", "direction": "Northbound"}
                ]
            }
        }
