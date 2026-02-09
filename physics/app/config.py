"""
AXIOM Urban V2.0 - Physics Engine Configuration

Environment-based configuration for the physics gRPC service.
"""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class PhysicsConfig:
    """Configuration for physics engine."""
    
    # Database
    database_url: str = "postgresql://axiom:axiom_secret@localhost:5432/axiom"
    
    # gRPC Server
    grpc_port: int = 50051
    max_workers: int = 2
    
    # LWR Model Parameters
    default_free_flow_speed: float = 60.0  # km/hr
    default_jam_density: float = 120.0     # vehicles/km/lane
    critical_shockwave_threshold: float = -15.0  # km/hr
    
    # Braess Detection Parameters
    default_capacity_increase: float = 1.5  # 50% increase
    frank_wolfe_max_iterations: int = 50
    frank_wolfe_gap_threshold: float = 0.01
    bpr_alpha: float = 0.15
    bpr_beta: float = 4.0
    
    # Logging
    log_level: str = "INFO"
    
    @classmethod
    def from_env(cls) -> "PhysicsConfig":
        """Load configuration from environment variables."""
        return cls(
            database_url=os.getenv(
                "DATABASE_URL",
                "postgresql://axiom:axiom_secret@localhost:5432/axiom"
            ),
            grpc_port=int(os.getenv("GRPC_PORT", "50051")),
            max_workers=int(os.getenv("MAX_WORKERS", "2")),
            default_free_flow_speed=float(os.getenv("DEFAULT_FREE_FLOW_SPEED", "60.0")),
            default_jam_density=float(os.getenv("DEFAULT_JAM_DENSITY", "120.0")),
            critical_shockwave_threshold=float(os.getenv("CRITICAL_SHOCKWAVE_THRESHOLD", "-15.0")),
            default_capacity_increase=float(os.getenv("DEFAULT_CAPACITY_INCREASE", "1.5")),
            frank_wolfe_max_iterations=int(os.getenv("FRANK_WOLFE_MAX_ITERATIONS", "50")),
            frank_wolfe_gap_threshold=float(os.getenv("FRANK_WOLFE_GAP_THRESHOLD", "0.01")),
            bpr_alpha=float(os.getenv("BPR_ALPHA", "0.15")),
            bpr_beta=float(os.getenv("BPR_BETA", "4.0")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


# Global config instance
_config: Optional[PhysicsConfig] = None


def get_config() -> PhysicsConfig:
    """Get configuration singleton."""
    global _config
    if _config is None:
        _config = PhysicsConfig.from_env()
    return _config
