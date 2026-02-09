"""
Tests for Data Trust Models

Sprint 2 Task S2-T5: Verify trust level models and confidence scoring.
"""

import pytest
from pydantic import ValidationError
from uuid import uuid4

from app.infrastructure.database.models.data_trust import (
    TrustLevel,
    DataSource,
    ExtractedField,
    DocumentMetadata,
    ExtractedData,
    TrafficDataExtraction,
    TRUST_LEVEL_WEIGHTS,
    calculate_weighted_confidence,
    aggregate_confidence_scores,
)


class TestTrustLevel:
    """Tests for TrustLevel enum."""

    def test_trust_level_values(self):
        """Verify all trust level values exist."""
        assert TrustLevel.VERIFIED.value == "verified"
        assert TrustLevel.HIGH.value == "high"
        assert TrustLevel.MEDIUM.value == "medium"
        assert TrustLevel.LOW.value == "low"

    def test_trust_level_from_string(self):
        """Test creating TrustLevel from string."""
        assert TrustLevel("verified") == TrustLevel.VERIFIED
        assert TrustLevel("high") == TrustLevel.HIGH
        assert TrustLevel("medium") == TrustLevel.MEDIUM
        assert TrustLevel("low") == TrustLevel.LOW

    def test_invalid_trust_level_raises_error(self):
        """Invalid trust level string should raise ValueError."""
        with pytest.raises(ValueError):
            TrustLevel("invalid")


class TestDataSource:
    """Tests for DataSource enum."""

    def test_data_source_values(self):
        """Verify all data source values."""
        assert DataSource.CSV_UPLOAD.value == "csv_upload"
        assert DataSource.PDF_SCAN.value == "pdf_scan"
        assert DataSource.IMAGE_OCR.value == "image_ocr"
        assert DataSource.MANUAL_ENTRY.value == "manual_entry"
        assert DataSource.API_FETCH.value == "api_fetch"


class TestExtractedField:
    """Tests for ExtractedField model."""

    def test_field_creation(self):
        """Test creating extracted field."""
        field = ExtractedField(
            field_name="volume",
            value=5000,
            confidence=0.85,
        )
        assert field.field_name == "volume"
        assert field.value == 5000
        assert field.confidence == 0.85

    def test_field_with_source_text(self):
        """Test field with source text."""
        field = ExtractedField(
            field_name="location",
            value="Main Street",
            confidence=0.9,
            source_text="Survey location: Main Street",
        )
        assert field.source_text == "Survey location: Main Street"

    def test_confidence_validation_lower_bound(self):
        """Confidence must be >= 0.0."""
        with pytest.raises(ValidationError):
            ExtractedField(
                field_name="test",
                value=1,
                confidence=-0.1,
            )

    def test_confidence_validation_upper_bound(self):
        """Confidence must be <= 1.0."""
        with pytest.raises(ValidationError):
            ExtractedField(
                field_name="test",
                value=1,
                confidence=1.1,
            )

    def test_confidence_boundary_values(self):
        """Confidence at 0.0 and 1.0 should be valid."""
        field_zero = ExtractedField(
            field_name="test",
            value=1,
            confidence=0.0,
        )
        assert field_zero.confidence == 0.0

        field_one = ExtractedField(
            field_name="test",
            value=1,
            confidence=1.0,
        )
        assert field_one.confidence == 1.0


class TestDocumentMetadata:
    """Tests for DocumentMetadata model."""

    def test_metadata_creation(self):
        """Test creating document metadata."""
        metadata = DocumentMetadata(
            filename="traffic_data.csv",
            content_type="text/csv",
            file_size_bytes=1024,
            trust_level=TrustLevel.HIGH,
            source_type=DataSource.CSV_UPLOAD,
        )
        assert metadata.filename == "traffic_data.csv"
        assert metadata.content_type == "text/csv"
        assert metadata.file_size_bytes == 1024
        assert metadata.id is not None

    def test_metadata_default_trust_level(self):
        """Default trust level should be MEDIUM."""
        metadata = DocumentMetadata(
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=100,
            source_type=DataSource.CSV_UPLOAD,
        )
        assert metadata.trust_level == TrustLevel.MEDIUM

    def test_metadata_auto_generates_id(self):
        """Metadata should auto-generate UUID."""
        metadata1 = DocumentMetadata(
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=100,
            source_type=DataSource.CSV_UPLOAD,
        )
        metadata2 = DocumentMetadata(
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=100,
            source_type=DataSource.CSV_UPLOAD,
        )
        assert metadata1.id != metadata2.id


class TestTrustWeights:
    """Tests for trust level weights."""

    def test_weights_exist_for_all_levels(self):
        """All trust levels should have weights."""
        for level in TrustLevel:
            assert level in TRUST_LEVEL_WEIGHTS

    def test_weights_order(self):
        """VERIFIED > HIGH > MEDIUM > LOW."""
        assert TRUST_LEVEL_WEIGHTS[TrustLevel.VERIFIED] > TRUST_LEVEL_WEIGHTS[TrustLevel.HIGH]
        assert TRUST_LEVEL_WEIGHTS[TrustLevel.HIGH] > TRUST_LEVEL_WEIGHTS[TrustLevel.MEDIUM]
        assert TRUST_LEVEL_WEIGHTS[TrustLevel.MEDIUM] > TRUST_LEVEL_WEIGHTS[TrustLevel.LOW]

    def test_weights_in_range(self):
        """All weights should be between 0 and 1."""
        for weight in TRUST_LEVEL_WEIGHTS.values():
            assert 0 <= weight <= 1


class TestConfidenceCalculations:
    """Tests for confidence calculation functions."""

    def test_weighted_confidence_verified(self):
        """Verified data should maintain full confidence."""
        result = calculate_weighted_confidence(0.8, TrustLevel.VERIFIED)
        assert result == 0.8 * 1.0

    def test_weighted_confidence_low(self):
        """Low trust should reduce confidence."""
        result = calculate_weighted_confidence(0.8, TrustLevel.LOW)
        assert result == 0.8 * 0.2

    def test_aggregate_empty_fields(self):
        """Empty field list should return 0.0."""
        result = aggregate_confidence_scores([])
        assert result == 0.0

    def test_aggregate_single_field(self):
        """Single field should return its confidence."""
        fields = [
            ExtractedField(field_name="test", value=1, confidence=0.75),
        ]
        result = aggregate_confidence_scores(fields)
        assert result == 0.75

    def test_aggregate_multiple_fields(self):
        """Multiple fields should return average."""
        fields = [
            ExtractedField(field_name="a", value=1, confidence=0.8),
            ExtractedField(field_name="b", value=2, confidence=0.6),
        ]
        result = aggregate_confidence_scores(fields)
        assert result == 0.7


class TestTrafficDataExtraction:
    """Tests for TrafficDataExtraction model."""

    def test_extraction_creation(self):
        """Test creating traffic data extraction."""
        extraction = TrafficDataExtraction(
            document_id=uuid4(),
            trust_level=TrustLevel.HIGH,
            location_name="Main Junction",
            aadt=50000,
        )
        assert extraction.location_name == "Main Junction"
        assert extraction.aadt == 50000

    def test_extraction_with_coordinates(self):
        """Test extraction with lat/lon."""
        extraction = TrafficDataExtraction(
            document_id=uuid4(),
            trust_level=TrustLevel.MEDIUM,
            latitude=12.9172,
            longitude=77.6412,
        )
        assert extraction.latitude == 12.9172
        assert extraction.longitude == 77.6412

    def test_extraction_optional_fields_default_none(self):
        """Optional fields should default to None."""
        extraction = TrafficDataExtraction(
            document_id=uuid4(),
            trust_level=TrustLevel.LOW,
        )
        assert extraction.location_name is None
        assert extraction.aadt is None
        assert extraction.peak_hour_volume is None
