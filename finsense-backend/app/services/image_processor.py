"""
Image processing service module.
Handles image storage, management, and processing operations.
"""

import logging
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageEnhance, ImageFilter

    PIL_AVAILABLE = True
except ImportError:
    Image = None
    ImageEnhance = None
    ImageFilter = None
    PIL_AVAILABLE = False

# Type hints compatibility
if PIL_AVAILABLE and Image is not None:
    from PIL.Image import Image as PILImage
else:
    PILImage = "PIL.Image.Image"  # String type hint for when PIL is not available

from .ocr_service import OCRService, get_ocr_service
from .vision_service import VisionService, get_vision_service

logger = logging.getLogger(__name__)


class ImageProcessingError(Exception):
    """Base exception for image processing errors."""

    pass


class ImageProcessor:
    """
    Image processor for handling image storage, OCR, and management.
    Provides functionality for processing images extracted from documents.
    """

    def __init__(
        self,
        storage_base_path: str = "storage/images",
        ocr_service: Optional[OCRService] = None,
        vision_service: Optional[VisionService] = None,
    ):
        """
        Initialize image processor.

        Args:
            storage_base_path: Base path for image storage
            ocr_service: OCR service instance (deprecated)
            vision_service: Vision service instance for image understanding
        """
        self.storage_base_path = Path(storage_base_path)
        self.storage_base_path.mkdir(parents=True, exist_ok=True)

        self.ocr_service = ocr_service or get_ocr_service()
        self.vision_service = vision_service or get_vision_service()
        self.available = PIL_AVAILABLE

        if not PIL_AVAILABLE:
            logger.warning(
                "PIL/Pillow is not available. Image processing functionality will be limited."
            )

        logger.info(
            f"Image processor initialized with storage path: {self.storage_base_path}"
        )
        logger.info(f"Vision service available: {self.vision_service.is_available()}")

    def is_available(self) -> bool:
        """Check if image processing is available."""
        return self.available

    def save_image(
        self, image_data: bytes, filename: str, session_id: str, document_id: str = None
    ) -> str:
        """
        Save image data to storage with organized directory structure.

        Args:
            image_data: Raw image data as bytes
            filename: Original filename or desired filename
            session_id: Session ID for organization
            document_id: Optional document ID for further organization

        Returns:
            Path to saved image file

        Raises:
            ImageProcessingError: If image saving fails
        """
        try:
            # Create session directory
            session_dir = self.storage_base_path / session_id
            session_dir.mkdir(parents=True, exist_ok=True)

            # Create document subdirectory if provided
            if document_id:
                storage_dir = session_dir / document_id
            else:
                storage_dir = session_dir
            storage_dir.mkdir(parents=True, exist_ok=True)

            # Generate unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            unique_id = str(uuid.uuid4())[:8]
            file_extension = Path(filename).suffix.lower()

            if not file_extension:
                file_extension = ".png"  # Default extension

            new_filename = (
                f"{Path(filename).stem}_{timestamp}_{unique_id}{file_extension}"
            )
            image_path = storage_dir / new_filename

            # Save image data
            with open(image_path, "wb") as f:
                f.write(image_data)

            logger.debug(f"Saved image to: {image_path}")
            return str(image_path)

        except Exception as e:
            logger.error(f"Failed to save image {filename}: {e}")
            raise ImageProcessingError(f"Image saving failed: {e}")

    def save_pil_image(
        self,
        pil_image: PILImage,
        filename: str,
        session_id: str,
        document_id: str = None,
    ) -> str:
        """
        Save PIL Image object to storage.

        Args:
            pil_image: PIL Image object
            filename: Desired filename
            session_id: Session ID for organization
            document_id: Optional document ID

        Returns:
            Path to saved image file
        """
        if not self.available:
            raise ImageProcessingError("PIL is not available")

        try:
            # Create storage directory
            session_dir = self.storage_base_path / session_id
            session_dir.mkdir(parents=True, exist_ok=True)

            if document_id:
                storage_dir = session_dir / document_id
            else:
                storage_dir = session_dir
            storage_dir.mkdir(parents=True, exist_ok=True)

            # Generate unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            unique_id = str(uuid.uuid4())[:8]
            file_extension = Path(filename).suffix.lower()

            if not file_extension:
                file_extension = ".png"

            new_filename = (
                f"{Path(filename).stem}_{timestamp}_{unique_id}{file_extension}"
            )
            image_path = storage_dir / new_filename

            # Save PIL image
            pil_image.save(image_path)

            logger.debug(f"Saved PIL image to: {image_path}")
            return str(image_path)

        except Exception as e:
            logger.error(f"Failed to save PIL image {filename}: {e}")
            raise ImageProcessingError(f"PIL image saving failed: {e}")

    def process_image_with_ocr(self, image_path: str) -> Dict[str, any]:
        """
        Process an image (OCR disabled, optionally using vision understanding).

        Args:
            image_path: Path to the image file

        Returns:
            Dictionary containing processing results
        """
        result = {
            "image_path": image_path,
            "ocr_text": None,
            "vision_understanding": None,
            "confidence": 0.0,
            "has_text": False,
            "image_info": None,
            "processing_status": "ocr_disabled",
        }

        try:
            # Get image information
            image_info = self.get_image_info(image_path)
            result["image_info"] = image_info

            logger.debug(f"Image processed without OCR: {image_path}")

        except Exception as e:
            logger.error(f"Image processing failed for {image_path}: {e}")
            result["error"] = str(e)

        return result

    def process_image_with_vision(
        self, image_path: str, use_text_extraction: bool = False
    ) -> Dict[str, any]:
        """
        Process an image using vision understanding.

        Args:
            image_path: Path to the image file
            use_text_extraction: Whether to extract text or do general understanding

        Returns:
            Dictionary containing processing results
        """
        result = {
            "image_path": image_path,
            "vision_understanding": None,
            "extracted_text": None,
            "has_text": False,
            "image_info": None,
            "processing_status": "failed",
        }

        try:
            # Get image information
            image_info = self.get_image_info(image_path)
            result["image_info"] = image_info

            # Use vision service if available
            if self.vision_service.is_available():
                if use_text_extraction:
                    # Extract text specifically
                    extracted_text = self.vision_service.extract_text_from_image(
                        image_path
                    )
                    result["extracted_text"] = extracted_text
                    result["has_text"] = (
                        extracted_text is not None and len(extracted_text.strip()) > 0
                    )
                else:
                    # General financial document analysis
                    understanding = (
                        self.vision_service.analyze_financial_document_image(image_path)
                    )
                    result["vision_understanding"] = understanding

                result["processing_status"] = "completed"
                logger.debug(f"Vision processed image {image_path}")
            else:
                logger.warning("Vision service not available for image processing")
                result["processing_status"] = "vision_unavailable"

        except Exception as e:
            logger.error(f"Vision processing failed for {image_path}: {e}")
            result["error"] = str(e)

        return result

    def batch_process_images(self, image_paths: List[str]) -> List[Dict[str, any]]:
        """
        Process multiple images in batch (OCR disabled).

        Args:
            image_paths: List of image file paths

        Returns:
            List of processing results
        """
        results = []

        for image_path in image_paths:
            result = self.process_image_with_ocr(image_path)
            results.append(result)

        logger.info(f"Batch processed {len(image_paths)} images (OCR disabled)")
        return results

    def get_image_info(self, image_path: str) -> Optional[Dict[str, any]]:
        """
        Get information about an image file.

        Args:
            image_path: Path to the image file

        Returns:
            Dictionary with image information
        """
        if not self.available:
            return None

        try:
            with Image.open(image_path) as img:
                info = {
                    "width": img.width,
                    "height": img.height,
                    "mode": img.mode,
                    "format": img.format,
                    "size_bytes": Path(image_path).stat().st_size,
                    "aspect_ratio": img.width / img.height if img.height > 0 else 0,
                }

                # Add additional metadata if available
                if hasattr(img, "info") and img.info:
                    info["metadata"] = img.info

                return info

        except Exception as e:
            logger.error(f"Failed to get image info for {image_path}: {e}")
            return None

    def resize_image(
        self,
        image_path: str,
        max_width: int = 1920,
        max_height: int = 1080,
        quality: int = 85,
    ) -> str:
        """
        Resize an image while maintaining aspect ratio.

        Args:
            image_path: Path to the image file
            max_width: Maximum width
            max_height: Maximum height
            quality: JPEG quality (1-100)

        Returns:
            Path to resized image
        """
        if not self.available:
            raise ImageProcessingError("PIL is not available")

        try:
            with Image.open(image_path) as img:
                # Calculate new size maintaining aspect ratio
                img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)

                # Generate new filename
                path_obj = Path(image_path)
                resized_filename = f"{path_obj.stem}_resized{path_obj.suffix}"
                resized_path = path_obj.parent / resized_filename

                # Save resized image
                if img.format == "JPEG":
                    img.save(resized_path, "JPEG", quality=quality, optimize=True)
                else:
                    img.save(resized_path, optimize=True)

                logger.debug(f"Resized image saved to: {resized_path}")
                return str(resized_path)

        except Exception as e:
            logger.error(f"Image resizing failed for {image_path}: {e}")
            raise ImageProcessingError(f"Image resizing failed: {e}")

    def enhance_image_for_ocr(self, image_path: str) -> str:
        """
        Enhance an image to improve OCR accuracy.

        Args:
            image_path: Path to the image file

        Returns:
            Path to enhanced image
        """
        if not self.available:
            raise ImageProcessingError("PIL is not available")

        try:
            with Image.open(image_path) as img:
                # Safely convert to RGB if necessary (handle alpha channels)
                if img.mode in ("RGBA", "LA", "P"):
                    # Create white background
                    bg = Image.new("RGB", img.size, (255, 255, 255))
                    if img.mode == "P":
                        img = img.convert("RGBA")
                    # Paste image onto white background, using alpha channel as mask
                    bg.paste(
                        img,
                        mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None,
                    )
                    img = bg
                elif img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")

                # Enhance contrast
                enhancer = ImageEnhance.Contrast(img)
                img = enhancer.enhance(1.2)

                # Enhance sharpness
                enhancer = ImageEnhance.Sharpness(img)
                img = enhancer.enhance(1.1)

                # Apply slight denoising
                img = img.filter(ImageFilter.MedianFilter(size=3))

                # Generate enhanced filename
                path_obj = Path(image_path)
                enhanced_filename = f"{path_obj.stem}_enhanced{path_obj.suffix}"
                enhanced_path = path_obj.parent / enhanced_filename

                # Save enhanced image
                img.save(enhanced_path, quality=95, optimize=True)

                logger.debug(f"Enhanced image saved to: {enhanced_path}")
                return str(enhanced_path)

        except Exception as e:
            logger.error(f"Image enhancement failed for {image_path}: {e}")
            raise ImageProcessingError(f"Image enhancement failed: {e}")

    def is_image_file(self, file_path: str) -> bool:
        """
        Check if a file is a valid image.

        Args:
            file_path: Path to the file

        Returns:
            True if file is a valid image
        """
        if not self.available:
            return False

        try:
            with Image.open(file_path) as img:
                img.verify()
            return True
        except Exception:
            return False

    def get_supported_formats(self) -> List[str]:
        """
        Get list of supported image formats.

        Returns:
            List of supported format extensions
        """
        if not self.available:
            return []

        # Common image formats supported by PIL
        return [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif", ".webp"]

    def cleanup_session_images(self, session_id: str) -> bool:
        """
        Clean up all images for a session.

        Args:
            session_id: Session ID to clean up

        Returns:
            True if cleanup was successful
        """
        try:
            session_dir = self.storage_base_path / session_id

            if session_dir.exists():
                shutil.rmtree(session_dir)
                logger.info(f"Cleaned up images for session: {session_id}")
                return True
            else:
                logger.debug(f"No images found for session: {session_id}")
                return True

        except Exception as e:
            logger.error(f"Failed to cleanup images for session {session_id}: {e}")
            return False

    def get_session_image_stats(self, session_id: str) -> Dict[str, any]:
        """
        Get statistics about images in a session.

        Args:
            session_id: Session ID

        Returns:
            Dictionary with image statistics
        """
        stats = {
            "total_images": 0,
            "total_size_bytes": 0,
            "formats": {},
            "has_text_images": 0,
            "session_dir_exists": False,
        }

        try:
            session_dir = self.storage_base_path / session_id

            if session_dir.exists():
                stats["session_dir_exists"] = True

                for image_file in session_dir.rglob("*"):
                    if image_file.is_file() and self.is_image_file(str(image_file)):
                        stats["total_images"] += 1
                        stats["total_size_bytes"] += image_file.stat().st_size

                        # Count formats
                        format_ext = image_file.suffix.lower()
                        stats["formats"][format_ext] = (
                            stats["formats"].get(format_ext, 0) + 1
                        )

                        # Skip text detection since OCR is disabled
                        # stats["has_text_images"] remains 0

        except Exception as e:
            logger.error(f"Failed to get image stats for session {session_id}: {e}")
            stats["error"] = str(e)

        return stats

    def get_service_status(self) -> Dict[str, any]:
        """
        Get image processor service status.

        Returns:
            Dictionary with service status
        """
        status = {
            "available": self.available,
            "storage_path": str(self.storage_base_path),
            "supported_formats": self.get_supported_formats(),
            "ocr_available": False,  # OCR is disabled
            "vision_available": (
                self.vision_service.is_available() if self.vision_service else False
            ),
        }

        if self.vision_service:
            status["vision_info"] = self.vision_service.get_service_info()

        return status


# Global image processor instance
image_processor = ImageProcessor()


def get_image_processor() -> ImageProcessor:
    """
    Get the global image processor instance.

    Returns:
        ImageProcessor instance
    """
    return image_processor
