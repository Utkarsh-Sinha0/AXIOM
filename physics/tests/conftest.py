"""
AXIOM Urban V2.0 - Physics Engine Test Configuration

Pytest fixtures for physics engine testing.
"""

import os
import sys
from pathlib import Path

import pytest

# Set test environment variables
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://axiom:axiom_secret@localhost:5432/axiom_test")
os.environ.setdefault("GRPC_PORT", "50051")
os.environ.setdefault("LOG_LEVEL", "DEBUG")

# Ensure physics/app is the first import target for `app.*`
PHYSICS_ROOT = Path(__file__).resolve().parents[1]
if str(PHYSICS_ROOT) not in sys.path:
    sys.path.insert(0, str(PHYSICS_ROOT))


@pytest.fixture
def sample_corridor_links():
    """Sample corridor links for testing."""
    return [
        {
            "id": 1,
            "from_junction_id": 1,
            "to_junction_id": 2,
            "length_m": 500,
            "lane_count": 2,
            "capacity_vph": 3600,
            "free_flow_speed": 50,
            "highway_type": "primary",
            "current_aadt": 15000,
        },
        {
            "id": 2,
            "from_junction_id": 2,
            "to_junction_id": 3,
            "length_m": 800,
            "lane_count": 3,
            "capacity_vph": 5400,
            "free_flow_speed": 60,
            "highway_type": "primary",
            "current_aadt": 20000,
        },
        {
            "id": 3,
            "from_junction_id": 3,
            "to_junction_id": 4,
            "length_m": 600,
            "lane_count": 2,
            "capacity_vph": 3600,
            "free_flow_speed": 40,
            "highway_type": "secondary",
            "current_aadt": 12000,
        },
    ]


@pytest.fixture
def sample_corridor_junctions():
    """Sample corridor junctions for testing."""
    return [
        {"id": 1, "junction_type": "signal", "control_type": "signal"},
        {"id": 2, "junction_type": "4-way", "control_type": "signal"},
        {"id": 3, "junction_type": "roundabout", "control_type": "yield"},
        {"id": 4, "junction_type": "signal", "control_type": "signal"},
    ]


@pytest.fixture
def sample_demands(sample_corridor_junctions):
    """Sample OD demands for testing."""
    junctions = sample_corridor_junctions
    return {
        (junctions[0]["id"], junctions[-1]["id"]): 2000,  # Main demand
        (junctions[0]["id"], junctions[1]["id"]): 500,    # Short trip
    }
