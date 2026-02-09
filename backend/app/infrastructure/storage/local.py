"""
AXIOM Urban V3.0 - Local Storage Service

Sprint 2: File system adapter for document storage.
"""

import logging
import shutil
from pathlib import Path
from typing import BinaryIO, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class LocalStorageService:
    """
    Service for managing files on the local file system.
    
    Handles saving, retrieving, and deleting files in the configured
    storage directories.
    """

    def __init__(self, base_dir: Optional[Path] = None):
        """
        Initialize storage service.
        
        Args:
            base_dir: Optional override for base storage directory.
                      Defaults to settings.REPORTS_DIR's parent / 'uploads'
        """
        self.settings = get_settings()
        
        if base_dir:
            self.base_path = base_dir
        else:
            # Default to an 'uploads' directory sibling to 'reports'
            # or strictly inside the configured reports_dir if preferred.
            # For clear separation, let's use a distinct 'uploads' dir 
            # in the same parent root if possible, or just a subdir.
            
            # Using a dedicated 'storage' root would be ideal, but for now
            # let's base it off the configured path location.
            reports_path = Path(self.settings.reports_dir)
            self.base_path = reports_path.parent / "uploads"
            
        # Ensure directory exists
        self.base_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"LocalStorageService initialized at {self.base_path}")

    async def save_file(self, file_obj: BinaryIO, filename: str) -> str:
        """
        Save a file-like object to storage.
        
        Args:
            file_obj: Binary file object (e.g., UploadFile.file)
            filename: Name to save the file as (should be unique/sanitized)
            
        Returns:
            Relative path to the saved file
        """
        try:
            target_path = self.base_path / filename
            
            # Ensure we are writing to the expected directory (basic security)
            if not self._is_safe_path(target_path):
                raise ValueError(f"Unsafe file path: {filename}")

            with open(target_path, "wb") as buffer:
                shutil.copyfileobj(file_obj, buffer)
                
            logger.info(f"File saved: {target_path}")
            return filename
            
        except Exception as e:
            logger.error(f"Failed to save file {filename}: {e}")
            raise

    def get_file_path(self, relative_path: str) -> Path:
        """Get absolute path for a stored file."""
        return self.base_path / relative_path

    def delete_file(self, relative_path: str) -> bool:
        """
        Delete a file from storage.
        
        Returns:
            True if deleted, False if not found or failed
        """
        try:
            target_path = self.base_path / relative_path
            
            if not target_path.exists():
                logger.warning(f"File not found for deletion: {target_path}")
                return False
                
            target_path.unlink()
            logger.info(f"File deleted: {target_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting file {relative_path}: {e}")
            return False

    def _is_safe_path(self, path: Path) -> bool:
        """Verify path is within base directory to prevent traversal attacks."""
        try:
            # Resolve resolves symlinks and '..' components
            return self.base_path.resolve() in path.resolve().parents
        except Exception:
            return False
