"""
AXIOM Urban V2.0 - Report Storage Service

Manages storage of generated PDF reports to the filesystem
and updates database records.
"""

import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.infrastructure.database.models.reports import GeneratedReport

logger = logging.getLogger(__name__)
settings = get_settings()


class ReportStorageError(Exception):
    """Exception raised when report storage fails."""
    
    def __init__(self, message: str, report_id: Optional[UUID] = None):
        self.report_id = report_id
        super().__init__(f"Report storage failed: {message}")


class ReportStorage:
    """
    Report Storage Service.
    
    Saves PDF reports to the filesystem and updates the database
    with file metadata.
    
    Usage:
        storage = ReportStorage(session, base_dir="/var/lib/axiom/reports")
        path = await storage.save(job_id, pdf_bytes)
    """
    
    def __init__(
        self,
        session: Optional[AsyncSession] = None,
        base_dir: str | Path | None = None,
    ):
        """
        Initialize report storage.
        
        Args:
            session: Database session for updating records
            base_dir: Base directory for storing reports
        """
        self.session = session
        
        if base_dir is None:
            base_dir = settings.reports_dir
        
        self.base_dir = Path(base_dir)
        
        # Ensure base directory exists
        self._ensure_directory()
    
    def _ensure_directory(self) -> None:
        """Ensure the reports directory exists."""
        try:
            self.base_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Reports directory ensured: {self.base_dir}")
        except PermissionError as e:
            logger.error(f"Cannot create reports directory: {e}")
            # Don't raise here - we'll handle it when saving
        except Exception as e:
            logger.warning(f"Error ensuring reports directory: {e}")
    
    async def save(
        self,
        job_id: str | uuid.UUID,
        pdf_bytes: bytes,
        html_content: Optional[str] = None,
    ) -> dict:
        """
        Save PDF report to filesystem and update database.
        
        Args:
            job_id: Analysis job UUID
            pdf_bytes: PDF file content
            html_content: Optional HTML content to save
        
        Returns:
            Dict with success status, path, and metadata
        
        Raises:
            ReportStorageError: If storage fails
        """
        if isinstance(job_id, str):
            job_uuid = uuid.UUID(job_id)
        else:
            job_uuid = job_id
        
        job_id_str = str(job_uuid)
        
        try:
            # Generate filename
            pdf_filename = f"{job_id_str}.pdf"
            pdf_path = self.base_dir / pdf_filename
            
            # Write PDF file
            await self._write_file(pdf_path, pdf_bytes)
            
            # Calculate file size
            file_size_kb = len(pdf_bytes) // 1024
            
            # Optionally save HTML
            html_path = None
            if html_content:
                html_filename = f"{job_id_str}.html"
                html_path_obj = self.base_dir / html_filename
                await self._write_file(html_path_obj, html_content.encode('utf-8'))
                html_path = str(html_path_obj)
            
            # Update database if session provided
            if self.session:
                await self._update_database(
                    job_uuid,
                    str(pdf_path),
                    html_path,
                    file_size_kb,
                )
            
            logger.info(
                f"Report saved: {pdf_path}",
                extra={
                    "job_id": job_id_str,
                    "file_size_kb": file_size_kb,
                    "pdf_path": str(pdf_path),
                },
            )
            
            return {
                "success": True,
                "pdf_path": str(pdf_path),
                "html_path": html_path,
                "file_size_kb": file_size_kb,
                "filename": pdf_filename,
            }
        
        except PermissionError as e:
            error_msg = f"Permission denied writing report: {e}"
            logger.error(error_msg, extra={"job_id": job_id_str})
            return {
                "success": False,
                "error": error_msg,
            }
        
        except OSError as e:
            error_msg = f"OS error saving report: {e}"
            logger.error(error_msg, extra={"job_id": job_id_str})
            return {
                "success": False,
                "error": error_msg,
            }
        
        except Exception as e:
            error_msg = f"Failed to save report: {e}"
            logger.exception(error_msg, extra={"job_id": job_id_str})
            return {
                "success": False,
                "error": error_msg,
            }
    
    async def _write_file(self, path: Path, content: bytes) -> None:
        """
        Write content to file.
        
        Args:
            path: File path
            content: File content
        """
        # Ensure parent directory exists
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write file synchronously (could use aiofiles for async)
        with open(path, 'wb') as f:
            f.write(content)
    
    async def _update_database(
        self,
        job_id: uuid.UUID,
        pdf_path: str,
        html_path: Optional[str],
        file_size_kb: int,
    ) -> None:
        """
        Update database with report file information.
        
        Args:
            job_id: Analysis job UUID
            pdf_path: Path to PDF file
            html_path: Path to HTML file (optional)
            file_size_kb: File size in KB
        """
        # Check if report exists
        result = await self.session.execute(
            select(GeneratedReport).where(GeneratedReport.job_id == job_id)
        )
        report = result.scalar_one_or_none()
        
        if report:
            # Update existing report
            report.pdf_path = pdf_path
            if html_path:
                report.html_path = html_path
            report.file_size_kb = file_size_kb
        else:
            # Create new report record
            report = GeneratedReport(
                job_id=job_id,
                pdf_path=pdf_path,
                html_path=html_path,
                file_size_kb=file_size_kb,
                compliance_score=0,  # Will be updated by compliance stage
            )
            self.session.add(report)
        
        await self.session.commit()
        
        logger.debug(f"Database updated with report path for job {job_id}")
    
    async def get_report_path(self, job_id: str | uuid.UUID) -> Optional[str]:
        """
        Get the PDF path for a job.
        
        Args:
            job_id: Analysis job UUID
        
        Returns:
            PDF file path or None if not found
        """
        if isinstance(job_id, str):
            job_uuid = uuid.UUID(job_id)
        else:
            job_uuid = job_id
        
        # Check file exists
        pdf_path = self.base_dir / f"{job_uuid}.pdf"
        if pdf_path.exists():
            return str(pdf_path)
        
        # Check database
        if self.session:
            result = await self.session.execute(
                select(GeneratedReport.pdf_path).where(
                    GeneratedReport.job_id == job_uuid
                )
            )
            db_path = result.scalar_one_or_none()
            if db_path and Path(db_path).exists():
                return db_path
        
        return None
    
    async def delete_report(self, job_id: str | uuid.UUID) -> bool:
        """
        Delete report files for a job.
        
        Args:
            job_id: Analysis job UUID
        
        Returns:
            True if deleted, False otherwise
        """
        if isinstance(job_id, str):
            job_uuid = uuid.UUID(job_id)
        else:
            job_uuid = job_id
        
        try:
            # Delete PDF
            pdf_path = self.base_dir / f"{job_uuid}.pdf"
            if pdf_path.exists():
                pdf_path.unlink()
            
            # Delete HTML
            html_path = self.base_dir / f"{job_uuid}.html"
            if html_path.exists():
                html_path.unlink()
            
            logger.info(f"Deleted report files for job {job_uuid}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to delete report files: {e}")
            return False
    
    def get_public_url(self, job_id: str | uuid.UUID) -> str:
        """
        Get the public URL for a report.
        
        Args:
            job_id: Analysis job UUID
        
        Returns:
            Public URL path for the PDF
        """
        job_id_str = str(job_id) if isinstance(job_id, uuid.UUID) else job_id
        return f"/static/reports/{job_id_str}.pdf"
    
    def get_disk_usage(self) -> dict:
        """
        Get disk usage statistics for the reports directory.
        
        Returns:
            Dict with total files, total size, etc.
        """
        try:
            files = list(self.base_dir.glob("*.pdf"))
            total_size = sum(f.stat().st_size for f in files)
            
            return {
                "total_files": len(files),
                "total_size_mb": total_size / (1024 * 1024),
                "directory": str(self.base_dir),
            }
        except Exception as e:
            logger.warning(f"Error getting disk usage: {e}")
            return {
                "total_files": 0,
                "total_size_mb": 0,
                "directory": str(self.base_dir),
                "error": str(e),
            }


def get_report_storage(session: Optional[AsyncSession] = None) -> ReportStorage:
    """Get report storage instance."""
    return ReportStorage(session=session)
