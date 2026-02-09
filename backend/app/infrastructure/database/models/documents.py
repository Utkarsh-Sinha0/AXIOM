"""
AXIOM Urban V3.0 - Document Database Models

Sprint 2: Persistent storage for uploaded documents and extraction results.
"""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import Column, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.infrastructure.database.models.base import Base
from app.infrastructure.database.models.data_trust import DataSource, TrustLevel


class Document(Base):
    """
    Database model for uploaded traffic documents.
    
    Stores metadata about the original file, its processing status,
    and trust level assessment.
    """
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(100), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    storage_path = Column(String(512), nullable=False)  # Relative path in storage
    
    # Trust & Source
    trust_level = Column(Enum(TrustLevel), default=TrustLevel.MEDIUM, nullable=False)
    source_type = Column(Enum(DataSource), nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Processing Status
    status = Column(String(50), default="pending")  # pending, processing, completed, failed
    error_message = Column(Text, nullable=True)
    
    # Relationships
    extractions = relationship("DocumentExtraction", back_populates="document", cascade="all, delete-orphan")


class DocumentExtraction(Base):
    """
    Database model for data extracted from documents.
    
    Stores the structured data (JSON) and confidence scores
    resulting from the parsing/extraction pipelines.
    """
    __tablename__ = "document_extractions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False)
    
    # Extraction Results
    extracted_data = Column(JSONB, nullable=False)  # The full extracted JSON
    compliance_check_results = Column(JSONB, nullable=True)  # Results of IRC rule checks
    
    # Confidence Metrics
    overall_confidence = Column(Float, nullable=False)  # 0.0 to 1.0
    field_confidences = Column(JSONB, nullable=True)  # {"field_name": 0.95}
    
    # Metadata
    extractor_version = Column(String(50), nullable=True)  # e.g., "gemini-1.5-pro-v1"
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    document = relationship("Document", back_populates="extractions")
