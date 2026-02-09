"""
AXIOM Urban V3.0 - Data Trust Models

Sprint 2 Task S2-T5: Trust levels and confidence scores for extracted data.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class TrustLevel(str, Enum):
    """Trust level for data sources."""
    
    VERIFIED = "verified"    # Official government data (IRC, MORTH)
    HIGH = "high"            # Published studies, official surveys
    MEDIUM = "medium"        # Community reports, local observations
    LOW = "low"              # User estimates, unverified sources


class DataSource(str, Enum):
    """Source type for extracted data."""
    
    CSV_UPLOAD = "csv_upload"
    PDF_SCAN = "pdf_scan"
    IMAGE_OCR = "image_ocr"
    MANUAL_ENTRY = "manual_entry"
    API_FETCH = "api_fetch"


class ExtractedField(BaseModel):
    """Single extracted field with confidence score."""
    
    field_name: str
    value: Any
    confidence: float = Field(
        ge=0.0, le=1.0,
        description="Confidence score from 0.0 to 1.0"
    )
    source_text: Optional[str] = Field(
        default=None,
        description="Original text this value was extracted from"
    )


class DocumentMetadata(BaseModel):
    """Metadata for an uploaded document."""
    
    id: UUID = Field(default_factory=uuid4)
    filename: str
    content_type: str
    file_size_bytes: int
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    trust_level: TrustLevel = TrustLevel.MEDIUM
    source_type: DataSource


class ExtractedData(BaseModel):
    """Container for all extracted data from a document."""
    
    document_id: UUID
    extraction_timestamp: datetime = Field(default_factory=datetime.utcnow)
    trust_level: TrustLevel
    overall_confidence: float = Field(
        ge=0.0, le=1.0,
        description="Average confidence across all fields"
    )
    fields: list[ExtractedField] = Field(default_factory=list)
    raw_text: Optional[str] = Field(
        default=None,
        description="Raw extracted text before parsing"
    )
    errors: list[str] = Field(default_factory=list)


class TrafficDataExtraction(BaseModel):
    """Structured traffic data extracted from documents."""
    
    document_id: UUID
    trust_level: TrustLevel
    
    # Core traffic fields
    location_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    
    # Volume data
    aadt: Optional[int] = Field(
        default=None,
        description="Annual Average Daily Traffic"
    )
    peak_hour_volume: Optional[int] = None
    vehicle_count: Optional[int] = None
    
    # Temporal data
    observation_date: Optional[datetime] = None
    observation_time: Optional[str] = None
    
    # Speed data
    average_speed_kmph: Optional[float] = None
    speed_limit_kmph: Optional[int] = None
    
    # Confidence scores per field
    field_confidences: dict[str, float] = Field(default_factory=dict)
    
    # Notes
    notes: Optional[str] = None


# Trust level weights for aggregation
TRUST_LEVEL_WEIGHTS: dict[TrustLevel, float] = {
    TrustLevel.VERIFIED: 1.0,
    TrustLevel.HIGH: 0.8,
    TrustLevel.MEDIUM: 0.5,
    TrustLevel.LOW: 0.2,
}


def calculate_weighted_confidence(
    confidence: float,
    trust_level: TrustLevel,
) -> float:
    """
    Calculate weighted confidence based on trust level.
    
    Args:
        confidence: Raw confidence score (0.0-1.0)
        trust_level: Trust level of the data source
        
    Returns:
        Weighted confidence score
    """
    weight = TRUST_LEVEL_WEIGHTS.get(trust_level, 0.5)
    return confidence * weight


class TrustScoreAdapter:
    """
    Bidirectional adapter between categorical ``TrustLevel`` and
    continuous confidence scores (0.0 -- 1.0).

    Each trust level maps to a sub-range.  ``to_continuous`` interpolates
    within that range using a raw confidence value, while
    ``to_categorical`` maps a continuous score back to a level.
    """

    LEVEL_RANGES: dict[TrustLevel, tuple[float, float]] = {
        TrustLevel.VERIFIED: (0.90, 1.00),
        TrustLevel.HIGH:     (0.75, 0.89),
        TrustLevel.MEDIUM:   (0.50, 0.74),
        TrustLevel.LOW:      (0.20, 0.49),
    }

    @classmethod
    def to_continuous(cls, level: TrustLevel, confidence: float = 0.5) -> float:
        """
        Convert a categorical trust level + raw confidence into a single
        continuous score within the level's sub-range.

        Args:
            level: Categorical trust level.
            confidence: Raw confidence from extraction (0.0 -- 1.0).

        Returns:
            Weighted continuous score.
        """
        low, high = cls.LEVEL_RANGES.get(level, (0.20, 0.49))
        clamped = max(0.0, min(1.0, confidence))
        return low + clamped * (high - low)

    @classmethod
    def to_categorical(cls, score: float) -> TrustLevel:
        """
        Convert a continuous score back to the closest categorical
        trust level.

        Args:
            score: Continuous confidence score (0.0 -- 1.0).

        Returns:
            Matching ``TrustLevel``.
        """
        for level, (low, high) in cls.LEVEL_RANGES.items():
            if low <= score <= high:
                return level
        return TrustLevel.LOW if score < 0.20 else TrustLevel.VERIFIED


def aggregate_confidence_scores(
    fields: list[ExtractedField],
) -> float:
    """
    Calculate overall confidence from multiple extracted fields.
    
    Args:
        fields: List of extracted fields with confidence scores
        
    Returns:
        Average confidence score, or 0.0 if no fields
    """
    if not fields:
        return 0.0
    
    total_confidence = sum(f.confidence for f in fields)
    return total_confidence / len(fields)
