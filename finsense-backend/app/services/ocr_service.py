"""
OCR (Optical Character Recognition) service module.
Provides text extraction from images using local PaddleOCR backend.
"""

import logging
import os
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

try:
    import pytesseract
    from PIL import Image

    TESSERACT_AVAILABLE = True
except ImportError:
    pytesseract = None
    Image = None
    TESSERACT_AVAILABLE = False

# PaddleOCR backend (preferred)
try:
    from paddleocr import PaddleOCR  # type: ignore
    PADDLE_AVAILABLE = True
except Exception:
    PaddleOCR = None  # type: ignore
    PADDLE_AVAILABLE = False

# Type hints compatibility
if TESSERACT_AVAILABLE and Image is not None:
    from PIL.Image import Image as PILImage
else:
    PILImage = "PIL.Image.Image"  # String type hint for when PIL is not available

logger = logging.getLogger(__name__)


class OCRError(Exception):
    """Base exception for OCR-related errors."""

    pass


class OCRService:
    """
    OCR service using PaddleOCR for local text extraction.
    支持中英文，默认CPU运行；如需GPU可在初始化时设置 use_gpu=True。
    """

    def __init__(self, languages: List[str] = None, use_gpu: bool = False):
        """
        Initialize OCR service.

        Args:
            languages: List of PaddleOCR language codes (e.g., ["ch"], ["en"]).
            use_gpu: Whether to enable GPU acceleration for PaddleOCR.
        """
        # PaddleOCR 使用 "ch" 作为中文+英文通用模型
        self.languages = languages or ["ch"]
        self.use_gpu = use_gpu

        self.available = False
        self._ocr = None

        if not PADDLE_AVAILABLE:
            logger.warning("PaddleOCR 未安装，OCR 服务不可用")
            return

        try:
            lang = self.languages[0] if self.languages else "ch"
            # 初始化 PaddleOCR 实例
            self._ocr = PaddleOCR(
                use_angle_cls=True,
                lang=lang,
            )
            self.available = True
            logger.info(
                f"✓ 本地 OCR (PaddleOCR) 已初始化: lang={lang}"
            )
        except Exception as e:
            logger.error(f"PaddleOCR 初始化失败: {e}")
            self.available = False

    def is_available(self) -> bool:
        """Check if OCR service is available."""
        return self.available

    def extract_text_from_image(self, image_path: str) -> Optional[str]:
        """
        使用 PaddleOCR 从图片路径提取文字。
        返回按行拼接的文本，无法识别返回 None。
        """
        if not self.available or self._ocr is None:
            return None

        try:
            result = self._ocr.ocr(image_path)
            if not result:
                return None

            lines: List[str] = []
            for page in result:
                if not page:
                    continue
                for item in page:
                    try:
                        # item 可能是 (bbox, (text, score)) 或 dict
                        text = item[1][0] if not isinstance(item, dict) else item.get("text", "")
                        text = self._clean_extracted_text(text)
                        if text:
                            lines.append(text)
                    except Exception:
                        continue

            return "\n".join(lines) if lines else None
        except Exception as e:
            logger.error(f"PaddleOCR 识别失败 {image_path}: {e}")
            return None

    def extract_text_with_confidence(
        self, image_path: str
    ) -> Tuple[Optional[str], float]:
        if not self.available or self._ocr is None:
            return None, 0.0

        try:
            result = self._ocr.ocr(image_path)
            if not result:
                return None, 0.0

            texts: List[str] = []
            scores: List[float] = []
            for page in result:
                if not page:
                    continue
                for item in page:
                    try:
                        if isinstance(item, dict):
                            text = item.get("text", "")
                            score = float(item.get("score", 0.0))
                        else:
                            text = item[1][0]
                            score = float(item[1][1])
                        text = self._clean_extracted_text(text)
                        if text:
                            texts.append(text)
                            scores.append(score)
                    except Exception:
                        continue

            if not texts:
                return None, 0.0
            avg_score = sum(scores) / len(scores) if scores else 0.0
            return "\n".join(texts), float(avg_score)
        except Exception:
            return None, 0.0

    def extract_text_from_pil_image(self, pil_image: "PILImage") -> Optional[str]:
        if not self.available or self._ocr is None:
            return None
        try:
            if pil_image.mode != "RGB":
                pil_image = pil_image.convert("RGB")
            import numpy as _np  # local import to avoid hard dep issues
            arr = _np.array(pil_image)
            result = self._ocr.ocr(arr)
            if not result:
                return None
            lines: List[str] = []
            for page in result:
                if not page:
                    continue
                for item in page:
                    try:
                        text = item[1][0] if not isinstance(item, dict) else item.get("text", "")
                        text = self._clean_extracted_text(text)
                        if text:
                            lines.append(text)
                    except Exception:
                        continue
            return "\n".join(lines) if lines else None
        except Exception as e:
            logger.error(f"PaddleOCR PIL 识别失败: {e}")
            return None

    def batch_extract_text(
        self, image_paths: List[str]
    ) -> List[Tuple[str, Optional[str]]]:
        results: List[Tuple[str, Optional[str]]] = []
        for path in image_paths:
            results.append((path, self.extract_text_from_image(path)))
        return results

    def is_text_image(self, image_path: str, min_confidence: float = 0.3) -> bool:
        try:
            text, score = self.extract_text_with_confidence(image_path)
            return bool(text and text.strip()) and score >= min_confidence
        except Exception:
            return False

    def _preprocess_image(self, image: PILImage) -> PILImage:
        """
        Preprocess image to improve OCR accuracy.

        Args:
            image: PIL Image object

        Returns:
            Preprocessed PIL Image
        """
        try:
            # Safely convert to RGB if necessary (handle alpha channels)
            if image.mode in ("RGBA", "LA", "P"):
                # Create white background
                bg = Image.new("RGB", image.size, (255, 255, 255))
                if image.mode == "P":
                    image = image.convert("RGBA")
                # Paste image onto white background, using alpha channel as mask
                bg.paste(
                    image,
                    mask=image.split()[-1] if image.mode in ("RGBA", "LA") else None,
                )
                image = bg
            elif image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            # Resize if image is too small (OCR works better on larger images)
            width, height = image.size
            if width < 300 or height < 300:
                scale_factor = max(300 / width, 300 / height)
                new_width = int(width * scale_factor)
                new_height = int(height * scale_factor)
                image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # Enhance contrast and sharpness for better OCR
            from PIL import ImageEnhance

            # Increase contrast
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(1.2)

            # Increase sharpness
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(1.1)

            return image

        except Exception as e:
            logger.warning(f"Image preprocessing failed: {e}")
            return image

    def _get_ocr_config(self) -> str:
        """
        Get Tesseract OCR configuration string.

        Returns:
            OCR configuration string
        """
        # PSM (Page Segmentation Mode) options:
        # 6: Uniform block of text
        # 7: Single text line
        # 8: Single word
        # 11: Sparse text
        # 12: Sparse text with OSD (Orientation and Script Detection)

        # Use a less restrictive configuration for better confidence scores
        config = "--psm 6"

        return config

    def _clean_extracted_text(self, text: str) -> str:
        """
        Clean and normalize extracted text.

        Args:
            text: Raw extracted text

        Returns:
            Cleaned text
        """
        if not text:
            return ""

        # Remove excessive whitespace
        cleaned = " ".join(text.split())

        # Remove common OCR artifacts
        artifacts = ["|", "~", "`", "^"]
        for artifact in artifacts:
            cleaned = cleaned.replace(artifact, "")

        # Remove lines with only special characters
        lines = cleaned.split("\n")
        valid_lines = []

        for line in lines:
            line = line.strip()
            if line and any(c.isalnum() for c in line):
                valid_lines.append(line)

        return "\n".join(valid_lines).strip()

    def get_supported_languages(self) -> List[str]:
        return self.languages

    def get_service_info(self) -> dict:
        return {
            "available": self.available,
            "backend": "paddleocr",
            "languages": self.languages,
            "gpu": self.use_gpu,
        }


# Global OCR service instance (default: Chinese+English model)
ocr_service = OCRService(languages=["ch"], use_gpu=False)


def get_ocr_service() -> OCRService:
    """
    Get the global OCR service instance.

    Returns:
        OCRService instance
    """
    return ocr_service
