"""
Document processing service module.
Provides base classes and factory pattern for document processing.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class TextChunk:
    """Represents a chunk of text extracted from a document."""

    content: str
    page_number: int
    paragraph_index: int
    position_x: float
    position_y: float


@dataclass
class ImageData:
    """Represents image data extracted from a document."""

    image_path: str
    page_number: int
    position_x: float
    position_y: float
    width: float
    height: float
    ocr_text: Optional[str] = None


@dataclass
class TableData:
    """Represents table data extracted from a document."""

    page_number: int
    position_x: float
    position_y: float
    table_data: Dict[str, Any]
    table_text: str
    associated_title: Optional[str] = None  # 关联的标题文本
    title_distance: Optional[float] = None  # 标题距离表格的距离


@dataclass
class ChartData:
    """Represents structured chart data extracted from a document image."""

    page_number: int
    position_x: float
    position_y: float
    image_path: Optional[str] = None
    chart_type: Optional[str] = None
    title: Optional[str] = None
    associated_title: Optional[str] = None
    title_distance: Optional[float] = None
    x_axis_label: Optional[str] = None
    y_axis_label: Optional[str] = None
    series: Optional[Dict[str, Any]] = None
    data_points: Optional[List[Dict[str, Any]]] = None
    summary: Optional[str] = None


@dataclass
class FormulaData:
    """Represents formula data extracted from a document."""

    page_number: int
    position_x: float
    position_y: float
    latex_content: str
    text_description: str


@dataclass
class DocumentResult:
    """Result of document processing containing all extracted content."""

    text_chunks: List[TextChunk]
    images: List[ImageData]
    tables: List[TableData]
    formulas: List[FormulaData]
    total_pages: int
    processing_status: str = "completed"
    error_message: Optional[str] = None
    charts: Optional[List[ChartData]] = None


class DocumentProcessor(ABC):
    """Abstract base class for document processors."""

    @abstractmethod
    def can_process(self, file_path: str) -> bool:
        """Check if this processor can handle the given file type."""
        pass

    @abstractmethod
    def process_document(self, file_path: str) -> DocumentResult:
        """Process the document and extract all content."""
        pass

    @abstractmethod
    def extract_text_chunks(self, document_content: Any) -> List[TextChunk]:
        """Extract text chunks from document content."""
        pass

    @abstractmethod
    def extract_images(self, document_content: Any) -> List[ImageData]:
        """Extract images from document content."""
        pass

    @abstractmethod
    def extract_tables(self, document_content: Any) -> List[TableData]:
        """Extract tables from document content."""
        pass

    @abstractmethod
    def extract_formulas(self, document_content: Any) -> List[FormulaData]:
        """Extract formulas from document content."""
        pass


class DocumentProcessorFactory:
    """Factory class for creating appropriate document processors."""

    def __init__(self):
        self._processors: List[DocumentProcessor] = []

    def register_processor(self, processor: DocumentProcessor):
        """Register a document processor."""
        self._processors.append(processor)
        logger.info(f"Registered processor: {processor.__class__.__name__}")

    def get_processor(self, file_path: str) -> Optional[DocumentProcessor]:
        """Get the appropriate processor for the given file."""
        for processor in self._processors:
            if processor.can_process(file_path):
                return processor
        return None

    def get_supported_extensions(self) -> List[str]:
        """Get list of all supported file extensions."""
        extensions = []
        for processor in self._processors:
            if hasattr(processor, "supported_extensions"):
                extensions.extend(processor.supported_extensions)
        return list(set(extensions))


# Global factory instance
document_processor_factory = DocumentProcessorFactory()


class DocumentProcessingError(Exception):
    """Base exception for document processing errors."""

    pass


class UnsupportedFileTypeError(DocumentProcessingError):
    """Raised when file type is not supported."""

    pass


class ProcessingFailedError(DocumentProcessingError):
    """Raised when document processing fails."""

    pass
