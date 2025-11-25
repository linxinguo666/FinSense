"""
Basic text processor for plain text files.
Demonstrates the document processor interface implementation.
"""

import logging
from pathlib import Path
from typing import Any, List

from ..document_processor import (
    DocumentProcessor,
    DocumentResult,
    FormulaData,
    ImageData,
    ProcessingFailedError,
    TableData,
    TextChunk,
)

logger = logging.getLogger(__name__)


class TextProcessor(DocumentProcessor):
    """Processor for plain text files (.txt, .md)."""

    supported_extensions = [".txt"]

    def can_process(self, file_path: str) -> bool:
        """Check if this processor can handle the given file type."""
        file_extension = Path(file_path).suffix.lower()
        return file_extension in self.supported_extensions

    def process_document(self, file_path: str) -> DocumentResult:
        """Process the text document and extract content."""
        try:
            logger.info(f"Processing text document: {file_path}")

            # Read the file content
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Extract text chunks
            text_chunks = self.extract_text_chunks(content)

            # Text files don't have images, tables, or formulas
            images = []
            tables = []
            formulas = []

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=1,  # Text files are considered single page
                processing_status="completed",
            )

            logger.info(
                f"Successfully processed text document with {len(text_chunks)} chunks"
            )
            return result

        except Exception as e:
            logger.error(f"Failed to process text document {file_path}: {e}")
            raise ProcessingFailedError(f"Text processing failed: {e}")

    def extract_text_chunks(self, document_content: str) -> List[TextChunk]:
        """Extract text chunks from document content."""
        chunks = []

        # Split content into paragraphs
        paragraphs = document_content.split("\n\n")

        for i, paragraph in enumerate(paragraphs):
            paragraph = paragraph.strip()
            if paragraph:  # Skip empty paragraphs
                chunk = TextChunk(
                    content=paragraph,
                    page_number=1,  # Text files are single page
                    paragraph_index=i,
                    position_x=0.0,  # No position info for text files
                    position_y=float(i * 20),  # Approximate line position
                )
                chunks.append(chunk)

        # If no paragraphs found, treat entire content as one chunk
        if not chunks and document_content.strip():
            chunk = TextChunk(
                content=document_content.strip(),
                page_number=1,
                paragraph_index=0,
                position_x=0.0,
                position_y=0.0,
            )
            chunks.append(chunk)

        return chunks

    def extract_images(self, document_content: Any) -> List[ImageData]:
        """Extract images from document content."""
        # Text files don't contain images
        return []

    def extract_tables(self, document_content: Any) -> List[TableData]:
        """Extract tables from document content."""
        # Basic text files don't contain structured tables
        return []

    def extract_formulas(self, document_content: Any) -> List[FormulaData]:
        """Extract formulas from document content."""
        # Text files don't contain mathematical formulas
        return []
