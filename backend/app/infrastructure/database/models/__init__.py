"""
AXIOM Urban V2.0 - SQLAlchemy ORM Models

All models are exported from this module for easy importing:
    from app.infrastructure.database.models import AnalysisJob, Corridor, CorridorLink, ...
"""

from .base import Base, TimestampMixin, UUIDMixin
from .jobs import AnalysisJob, JobStatus
from .corridors import Corridor, CorridorJunction, CorridorLink
from .physics import PhysicsResult
from .reports import AgentThought, GeneratedReport, ConsolidatedReport, CacheMetadata
from .documents import Document, DocumentExtraction
from .users import User
from .calibration import CalibrationRun, CalibrationStatus
from .design_alternatives import (
    BaselineScenario,
    DesignAlternative,
    DesignComparison,
    DesignStatus,
    EvaluationTier,
    JunctionType,
)

__all__ = [
    # Base classes
    "Base",
    "TimestampMixin",
    "UUIDMixin",
    # Jobs
    "AnalysisJob",
    "JobStatus",
    # Corridors
    "Corridor",
    "CorridorJunction",
    "CorridorLink",
    # Physics
    "PhysicsResult",
    # Reports
    "AgentThought",
    "GeneratedReport",
    "ConsolidatedReport",
    "CacheMetadata",
    # Documents
    "Document",
    "DocumentExtraction",
    # Users
    "User",
    # Calibration
    "CalibrationRun",
    "CalibrationStatus",
    # Design alternatives
    "BaselineScenario",
    "DesignAlternative",
    "DesignComparison",
    "DesignStatus",
    "EvaluationTier",
    "JunctionType",
]
