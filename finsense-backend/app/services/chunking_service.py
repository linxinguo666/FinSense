"""
Document chunking and vector generation service.
Handles intelligent text chunking and vector generation for all content types.
"""

import logging
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.services.document_processor import FormulaData, ImageData, TableData, TextChunk
from app.services.vector_service import VectorService, VectorServiceError

logger = logging.getLogger(__name__)


@dataclass
class ChunkWithVector:
    """Text chunk with its corresponding vector embedding."""

    chunk: TextChunk
    embedding: List[float]


@dataclass
class ImageWithVector:
    """Image data with OCR text vector embedding."""

    image: ImageData
    embedding: Optional[List[float]] = None


@dataclass
class TableWithVector:
    """Table data with vector embedding."""

    table: TableData
    embedding: List[float]


@dataclass
class FormulaWithVector:
    """Formula data with vector embedding."""

    formula: FormulaData
    embedding: List[float]


class DocumentChunkingService:
    """Service for intelligent document chunking and vector generation."""

    def __init__(self, vector_service: VectorService):
        """
        Initialize the chunking service.

        Args:
            vector_service: Vector service for generating embeddings
        """
        self.vector_service = vector_service

        # Chunking parameters
        self.max_chunk_size = 1000  # Maximum characters per chunk
        self.min_chunk_size = 100  # Minimum characters per chunk
        self.overlap_size = 100  # Overlap between chunks

        # Sentence and paragraph delimiters
        self.sentence_delimiters = [".", "!", "?", "。", "！", "？"]
        self.paragraph_delimiters = ["\n\n", "\r\n\r\n"]

        logger.info("Initialized DocumentChunkingService")

    def chunk_and_vectorize_text(
        self, text_chunks: List[TextChunk]
    ) -> List[ChunkWithVector]:
        """
        Apply intelligent chunking to text chunks and generate vectors.

        Args:
            text_chunks: List of text chunks from document processing

        Returns:
            List of chunks with their vector embeddings
        """
        if not text_chunks:
            return []

        try:
            # Apply intelligent chunking
            refined_chunks = self._apply_intelligent_chunking(text_chunks)

            # Generate vectors for all chunks
            chunk_texts = [chunk.content for chunk in refined_chunks]
            embeddings = self.vector_service.generate_embeddings_batch(chunk_texts)

            # Combine chunks with their embeddings
            chunks_with_vectors = []
            for chunk, embedding in zip(refined_chunks, embeddings):
                chunks_with_vectors.append(
                    ChunkWithVector(chunk=chunk, embedding=embedding)
                )

            logger.info(
                f"Generated {len(chunks_with_vectors)} text chunks with vectors"
            )
            return chunks_with_vectors

        except Exception as e:
            logger.error(f"Failed to chunk and vectorize text: {e}")
            raise ChunkingServiceError(f"Failed to chunk and vectorize text: {e}")

    def vectorize_ocr_text(self, images: List[ImageData]) -> List[ImageWithVector]:
        """
        Generate vectors for OCR text from images.

        Args:
            images: List of image data with OCR text

        Returns:
            List of images with OCR text embeddings
        """
        if not images:
            return []

        try:
            images_with_vectors = []

            # Collect OCR texts that need vectorization
            ocr_texts = []
            ocr_indices = []

            for i, image in enumerate(images):
                if image.ocr_text and image.ocr_text.strip():
                    # Truncate OCR text to ensure API compatibility
                    truncated_text = self._truncate_text(
                        image.ocr_text, max_length=1800
                    )
                    ocr_texts.append(truncated_text)
                    ocr_indices.append(i)

            # Generate embeddings for OCR texts
            if ocr_texts:
                embeddings = self.vector_service.generate_embeddings_batch(ocr_texts)

                # Create mapping of embeddings
                embedding_map = {}
                for idx, embedding in zip(ocr_indices, embeddings):
                    embedding_map[idx] = embedding
            else:
                embedding_map = {}

            # Create ImageWithVector objects
            for i, image in enumerate(images):
                embedding = embedding_map.get(i)
                images_with_vectors.append(
                    ImageWithVector(image=image, embedding=embedding)
                )

            logger.info(f"Generated vectors for {len(ocr_texts)} OCR texts")
            return images_with_vectors

        except Exception as e:
            logger.error(f"Failed to vectorize OCR text: {e}")
            raise ChunkingServiceError(f"Failed to vectorize OCR text: {e}")

    def vectorize_table_data(self, tables: List[TableData]) -> List[TableWithVector]:
        """
        Generate vectors for table data.

        Args:
            tables: List of table data

        Returns:
            List of tables with vector embeddings
        """
        if not tables:
            return []

        try:
            # Extract table texts for vectorization
            table_texts = [
                self._truncate_text(table.table_text, max_length=1800)
                for table in tables
            ]

            # Generate embeddings
            embeddings = self.vector_service.generate_embeddings_batch(table_texts)

            # Combine tables with their embeddings
            tables_with_vectors = []
            for table, embedding in zip(tables, embeddings):
                tables_with_vectors.append(
                    TableWithVector(table=table, embedding=embedding)
                )

            logger.info(f"Generated vectors for {len(tables)} tables")
            return tables_with_vectors

        except Exception as e:
            logger.error(f"Failed to vectorize table data: {e}")
            raise ChunkingServiceError(f"Failed to vectorize table data: {e}")

    def vectorize_formula_data(
        self, formulas: List[FormulaData]
    ) -> List[FormulaWithVector]:
        """
        Generate vectors for formula data.

        Args:
            formulas: List of formula data

        Returns:
            List of formulas with vector embeddings
        """
        if not formulas:
            return []

        try:
            # Create combined text for each formula (LaTeX + description)
            formula_texts = []
            for formula in formulas:
                combined_text = f"{formula.latex_content}"
                if formula.text_description:
                    combined_text += f" {formula.text_description}"
                # Ensure text doesn't exceed API limits
                combined_text = self._truncate_text(combined_text, max_length=1800)
                formula_texts.append(combined_text)

            # Generate embeddings
            embeddings = self.vector_service.generate_embeddings_batch(formula_texts)

            # Combine formulas with their embeddings
            formulas_with_vectors = []
            for formula, embedding in zip(formulas, embeddings):
                formulas_with_vectors.append(
                    FormulaWithVector(formula=formula, embedding=embedding)
                )

            logger.info(f"Generated vectors for {len(formulas)} formulas")
            return formulas_with_vectors

        except Exception as e:
            logger.error(f"Failed to vectorize formula data: {e}")
            raise ChunkingServiceError(f"Failed to vectorize formula data: {e}")

    def _apply_intelligent_chunking(
        self, text_chunks: List[TextChunk]
    ) -> List[TextChunk]:
        """
        Apply intelligent chunking algorithm that considers document structure.

        Args:
            text_chunks: Original text chunks from document processing

        Returns:
            Refined text chunks with optimal sizes
        """
        refined_chunks = []

        for original_chunk in text_chunks:
            # If chunk is already optimal size, keep it
            if (
                self.min_chunk_size
                <= len(original_chunk.content)
                <= self.max_chunk_size
            ):
                refined_chunks.append(original_chunk)
                continue

            # If chunk is too small, try to merge with next chunk or keep as is
            if len(original_chunk.content) < self.min_chunk_size:
                refined_chunks.append(original_chunk)
                continue

            # If chunk is too large, split it intelligently
            if len(original_chunk.content) > self.max_chunk_size:
                sub_chunks = self._split_large_chunk(original_chunk)
                refined_chunks.extend(sub_chunks)
            else:
                refined_chunks.append(original_chunk)

        return refined_chunks

    def _truncate_text(self, text: str, max_length: int = 1800) -> str:
        """
        Truncate text to ensure it doesn't exceed API limits.

        Args:
            text: Text to truncate
            max_length: Maximum allowed length

        Returns:
            Truncated text
        """
        if not text:
            return ""

        # Remove excessive whitespace
        cleaned = " ".join(text.split())

        # Truncate if necessary
        if len(cleaned) > max_length:
            cleaned = cleaned[:max_length]
            logger.warning(
                f"Text truncated to {max_length} characters for API compatibility"
            )

        return cleaned

    def _split_large_chunk(self, chunk: TextChunk) -> List[TextChunk]:
        """
        Split a large chunk into smaller chunks while preserving structure.

        Args:
            chunk: Large text chunk to split

        Returns:
            List of smaller text chunks
        """
        content = chunk.content
        sub_chunks = []

        # Try to split by paragraphs first
        paragraphs = self._split_by_paragraphs(content)

        current_chunk_content = ""
        current_paragraph_index = chunk.paragraph_index

        for paragraph in paragraphs:
            # If adding this paragraph would exceed max size, create a new chunk
            if (
                len(current_chunk_content) + len(paragraph) > self.max_chunk_size
                and len(current_chunk_content) > 0
            ):

                # Create chunk from current content
                sub_chunks.append(
                    TextChunk(
                        content=current_chunk_content.strip(),
                        page_number=chunk.page_number,
                        paragraph_index=current_paragraph_index,
                        position_x=chunk.position_x,
                        position_y=chunk.position_y,
                    )
                )

                # Start new chunk with overlap
                overlap_text = self._get_overlap_text(current_chunk_content)
                current_chunk_content = overlap_text + paragraph
                current_paragraph_index += 1
            else:
                # Add paragraph to current chunk
                if current_chunk_content:
                    current_chunk_content += "\n\n" + paragraph
                else:
                    current_chunk_content = paragraph

        # Add the last chunk if it has content
        if current_chunk_content.strip():
            sub_chunks.append(
                TextChunk(
                    content=current_chunk_content.strip(),
                    page_number=chunk.page_number,
                    paragraph_index=current_paragraph_index,
                    position_x=chunk.position_x,
                    position_y=chunk.position_y,
                )
            )

        # If we still have chunks that are too large, split by sentences
        final_chunks = []
        for sub_chunk in sub_chunks:
            if len(sub_chunk.content) > self.max_chunk_size:
                sentence_chunks = self._split_by_sentences(sub_chunk)
                final_chunks.extend(sentence_chunks)
            else:
                final_chunks.append(sub_chunk)

        return final_chunks

    def _split_by_paragraphs(self, text: str) -> List[str]:
        """Split text by paragraph delimiters."""
        paragraphs = []
        current_paragraph = ""

        # Split by double newlines (paragraph breaks)
        parts = re.split(r"\n\s*\n", text)

        for part in parts:
            part = part.strip()
            if part:
                paragraphs.append(part)

        return paragraphs if paragraphs else [text]

    def _split_by_sentences(self, chunk: TextChunk) -> List[TextChunk]:
        """Split chunk by sentences when paragraph splitting isn't enough."""
        content = chunk.content
        sentences = self._extract_sentences(content)

        sub_chunks = []
        current_content = ""

        for sentence in sentences:
            # If adding this sentence would exceed max size, create new chunk
            if (
                len(current_content) + len(sentence) > self.max_chunk_size
                and len(current_content) > 0
            ):

                # Create chunk from current content
                sub_chunks.append(
                    TextChunk(
                        content=current_content.strip(),
                        page_number=chunk.page_number,
                        paragraph_index=chunk.paragraph_index,
                        position_x=chunk.position_x,
                        position_y=chunk.position_y,
                    )
                )

                # Start new chunk with overlap
                overlap_text = self._get_overlap_text(current_content)
                current_content = overlap_text + sentence
            else:
                # Add sentence to current chunk
                if current_content:
                    current_content += " " + sentence
                else:
                    current_content = sentence

        # Add the last chunk
        if current_content.strip():
            sub_chunks.append(
                TextChunk(
                    content=current_content.strip(),
                    page_number=chunk.page_number,
                    paragraph_index=chunk.paragraph_index,
                    position_x=chunk.position_x,
                    position_y=chunk.position_y,
                )
            )

        return sub_chunks

    def _extract_sentences(self, text: str) -> List[str]:
        """Extract sentences from text using multiple delimiters."""
        # Create pattern for sentence delimiters
        delimiter_pattern = "|".join(re.escape(d) for d in self.sentence_delimiters)

        # Split by sentence delimiters but keep the delimiter
        sentences = re.split(f"({delimiter_pattern})", text)

        # Reconstruct sentences with their delimiters
        reconstructed = []
        current_sentence = ""

        for part in sentences:
            if part in self.sentence_delimiters:
                current_sentence += part
                if current_sentence.strip():
                    reconstructed.append(current_sentence.strip())
                current_sentence = ""
            else:
                current_sentence += part

        # Add any remaining content
        if current_sentence.strip():
            reconstructed.append(current_sentence.strip())

        return reconstructed if reconstructed else [text]

    def _get_overlap_text(self, text: str) -> str:
        """Get overlap text from the end of current chunk."""
        if len(text) <= self.overlap_size:
            return text + " "

        # Try to get overlap at sentence boundary
        overlap_text = text[-self.overlap_size :]

        # Find the first sentence delimiter in the overlap
        for delimiter in self.sentence_delimiters:
            if delimiter in overlap_text:
                delimiter_pos = overlap_text.find(delimiter)
                overlap_text = overlap_text[delimiter_pos + 1 :].strip()
                break

        return overlap_text + " " if overlap_text else ""

    def get_chunking_stats(self) -> dict:
        """Get statistics about chunking configuration."""
        return {
            "max_chunk_size": self.max_chunk_size,
            "min_chunk_size": self.min_chunk_size,
            "overlap_size": self.overlap_size,
            "sentence_delimiters": self.sentence_delimiters,
            "paragraph_delimiters": self.paragraph_delimiters,
        }


class ChunkingServiceError(Exception):
    """Exception raised for chunking service operations."""

    pass


def create_chunking_service(vector_service: VectorService) -> DocumentChunkingService:
    """
    Create a document chunking service instance.

    Args:
        vector_service: Vector service for generating embeddings

    Returns:
        DocumentChunkingService instance
    """
    return DocumentChunkingService(vector_service)
