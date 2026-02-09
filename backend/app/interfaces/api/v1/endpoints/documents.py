"""
AXIOM Urban V3.0 - Document Upload API

Sprint 2 Task S2-T1: POST /api/v1/documents/upload for CSV, PDF, image uploads.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.application.services.document_service import DocumentService
from app.infrastructure.database.session import get_db
from app.infrastructure.database.models.data_trust import (
    DataSource,
    DocumentMetadata,
    TrustLevel,
)

logger = get_logger(__name__)

router = APIRouter(tags=["documents"])


@router.post(
    "/upload",
    response_model=DocumentMetadata,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document for data extraction",
    description="""
    Upload a ZIP bundle of traffic datasets for extraction.
    
    **Supported formats:**
    - GeoJSON, OSM XML, Shapefile
    - CSV, GTFS
    - PDF reports (scanned or digital)
    - Images (PNG, JPG) of traffic surveys
    
    The file will be stored securely and metadata recorded in the database.
    Parsing and extraction will be triggered asynchronously.
    """,
)
async def upload_document(
    file: UploadFile = File(..., description="Document file to upload"),
    trust_level: TrustLevel = Form(
        default=TrustLevel.MEDIUM,
        description="Trust level for this data source"
    ),
    db: AsyncSession = Depends(get_db),
) -> DocumentMetadata:
    """
    Upload a ZIP bundle for data extraction.
    """
    service = DocumentService(db)
    
    try:
        if not (file.filename or "").lower().endswith(".zip"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only .zip uploads are supported. Bundle all datasets into a single ZIP file.",
            )
        
        # Service handles the upload logic
        doc = await service.upload_document(file, trust_level)
        
        # Convert SQLAlchemy model to Pydantic schema
        return DocumentMetadata(
            id=doc.id,
            filename=doc.filename,
            content_type=doc.content_type,
            file_size_bytes=doc.file_size_bytes,
            uploaded_at=doc.created_at,
            trust_level=doc.trust_level,
            source_type=doc.source_type,
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document upload failed"
        )


@router.get(
    "/{document_id}",
    response_model=DocumentMetadata,
    summary="Get document metadata",
)
async def get_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> DocumentMetadata:
    """Get metadata for an uploaded document."""
    service = DocumentService(db)
    doc = await service.get_document(document_id)
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}"
        )
    
    return DocumentMetadata(
        id=doc.id,
        filename=doc.filename,
        content_type=doc.content_type,
        file_size_bytes=doc.file_size_bytes,
        uploaded_at=doc.created_at,
        trust_level=doc.trust_level,
        source_type=doc.source_type,
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete uploaded document",
)
async def delete_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an uploaded document and its file."""
    service = DocumentService(db)
    success = await service.delete_document(document_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}"
        )

@router.get(
    "",
    response_model=list[DocumentMetadata],
    summary="List uploaded documents",
)
async def list_documents(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List most recent uploaded documents."""
    service = DocumentService(db)
    docs = await service.list_documents(limit, offset)
    
    return [
        DocumentMetadata(
            id=doc.id,
            filename=doc.filename,
            content_type=doc.content_type,
            file_size_bytes=doc.file_size_bytes,
            uploaded_at=doc.created_at,
            trust_level=doc.trust_level,
            source_type=doc.source_type,
        )
        for doc in docs
    ]
