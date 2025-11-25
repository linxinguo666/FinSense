"""
File storage management service.
Handles local file system storage for uploaded documents and extracted content.
"""

import logging
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class FileStorageManager:
    """Manages file storage operations for the document processing system."""

    def __init__(self, base_storage_path: str = "storage"):
        """
        Initialize the file storage manager.

        Args:
            base_storage_path: Base directory for file storage
        """
        self.base_path = Path(base_storage_path)
        self.documents_path = self.base_path / "documents"
        self.images_path = self.base_path / "images"
        self.temp_path = self.base_path / "temp"

        # Create directories if they don't exist
        self._ensure_directories()

    def _ensure_directories(self):
        """Ensure all required directories exist."""
        directories = [
            self.base_path,
            self.documents_path,
            self.images_path,
            self.temp_path,
        ]

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Ensured directory exists: {directory}")

    def save_uploaded_file(
        self, file_content: bytes, original_filename: str, session_id: str
    ) -> Tuple[str, str]:
        """
        Save an uploaded file to the storage system.

        Args:
            file_content: The file content as bytes
            original_filename: Original filename from upload
            session_id: Session ID for organization

        Returns:
            Tuple of (file_id, file_path)
        """
        try:
            # Generate unique file ID
            file_id = str(uuid.uuid4())

            # Get file extension
            file_extension = Path(original_filename).suffix.lower()

            # Create session directory
            session_dir = self.documents_path / session_id
            session_dir.mkdir(exist_ok=True)

            # Create file path
            filename = f"{file_id}{file_extension}"
            file_path = session_dir / filename

            # Save file
            with open(file_path, "wb") as f:
                f.write(file_content)

            logger.info(f"Saved file: {filename} for session: {session_id}")
            return file_id, str(file_path)

        except Exception as e:
            logger.error(f"Failed to save uploaded file: {e}")
            raise FileStorageError(f"Failed to save file: {e}")

    def save_extracted_image(
        self,
        image_data: bytes,
        document_id: str,
        image_id: str,
        session_id: str,
        file_extension: str = ".png",
    ) -> str:
        """
        Save an extracted image from document processing.

        Args:
            image_data: Image data as bytes
            document_id: ID of the source document
            image_id: Unique ID for the image
            session_id: Session ID for organization
            file_extension: File extension for the image

        Returns:
            Path to the saved image file
        """
        try:
            # Create session and document directories
            session_dir = self.images_path / session_id
            doc_dir = session_dir / document_id
            doc_dir.mkdir(parents=True, exist_ok=True)

            # Create file path
            filename = f"{image_id}{file_extension}"
            file_path = doc_dir / filename

            # Save image
            with open(file_path, "wb") as f:
                f.write(image_data)

            logger.debug(f"Saved extracted image: {filename}")
            return str(file_path)

        except Exception as e:
            logger.error(f"Failed to save extracted image: {e}")
            raise FileStorageError(f"Failed to save image: {e}")

    def get_file_path(self, file_id: str, session_id: str) -> Optional[str]:
        """
        Get the file path for a given file ID and session.

        Args:
            file_id: The file ID
            session_id: Session ID

        Returns:
            File path if found, None otherwise
        """
        session_dir = self.documents_path / session_id

        if not session_dir.exists():
            return None

        # Search for file with matching ID (any extension)
        for file_path in session_dir.glob(f"{file_id}.*"):
            if file_path.is_file():
                return str(file_path)

        return None

    def delete_session_files(self, session_id: str) -> bool:
        """
        Delete all files associated with a session.

        Args:
            session_id: Session ID to delete files for

        Returns:
            True if successful, False otherwise
        """
        try:
            # Delete document files
            doc_session_dir = self.documents_path / session_id
            if doc_session_dir.exists():
                shutil.rmtree(doc_session_dir)
                logger.info(f"Deleted document files for session: {session_id}")

            # Delete image files
            img_session_dir = self.images_path / session_id
            if img_session_dir.exists():
                shutil.rmtree(img_session_dir)
                logger.info(f"Deleted image files for session: {session_id}")

            return True

        except Exception as e:
            logger.error(f"Failed to delete session files: {e}")
            return False

    def delete_file(self, file_path: str) -> bool:
        """
        Delete a specific file.

        Args:
            file_path: Path to the file to delete

        Returns:
            True if successful, False otherwise
        """
        try:
            file_path_obj = Path(file_path)
            if file_path_obj.exists():
                file_path_obj.unlink()
                logger.debug(f"Deleted file: {file_path}")
                return True
            return False

        except Exception as e:
            logger.error(f"Failed to delete file {file_path}: {e}")
            return False

    def get_file_info(self, file_path: str) -> Optional[dict]:
        """
        Get information about a file.

        Args:
            file_path: Path to the file

        Returns:
            Dictionary with file information or None if file doesn't exist
        """
        try:
            file_path_obj = Path(file_path)
            if not file_path_obj.exists():
                return None

            stat = file_path_obj.stat()
            return {
                "size": stat.st_size,
                "created": datetime.fromtimestamp(stat.st_ctime),
                "modified": datetime.fromtimestamp(stat.st_mtime),
                "extension": file_path_obj.suffix.lower(),
                "name": file_path_obj.name,
            }

        except Exception as e:
            logger.error(f"Failed to get file info for {file_path}: {e}")
            return None

    def create_temp_file(self, content: bytes, extension: str = ".tmp") -> str:
        """
        Create a temporary file.

        Args:
            content: File content as bytes
            extension: File extension

        Returns:
            Path to the temporary file
        """
        try:
            temp_id = str(uuid.uuid4())
            temp_file_path = self.temp_path / f"{temp_id}{extension}"

            with open(temp_file_path, "wb") as f:
                f.write(content)

            logger.debug(f"Created temporary file: {temp_file_path}")
            return str(temp_file_path)

        except Exception as e:
            logger.error(f"Failed to create temporary file: {e}")
            raise FileStorageError(f"Failed to create temporary file: {e}")

    def cleanup_temp_files(self, max_age_hours: int = 24):
        """
        Clean up temporary files older than specified age.

        Args:
            max_age_hours: Maximum age in hours for temp files
        """
        try:
            current_time = datetime.now()
            deleted_count = 0

            for temp_file in self.temp_path.glob("*"):
                if temp_file.is_file():
                    file_age = current_time - datetime.fromtimestamp(
                        temp_file.stat().st_mtime
                    )
                    if file_age.total_seconds() > (max_age_hours * 3600):
                        temp_file.unlink()
                        deleted_count += 1

            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} temporary files")

        except Exception as e:
            logger.error(f"Failed to cleanup temporary files: {e}")


class FileStorageError(Exception):
    """Exception raised for file storage operations."""

    pass


# Global file storage manager instance
file_storage_manager = FileStorageManager()
