"""
Services module for document processing and RAG functionality.

This module provides:
- Document processing with factory pattern
- File storage management
- Vector generation using OpenAI embeddings
- Unified service management
"""

from .chunking_service import (
    ChunkingServiceError,
    ChunkWithVector,
    DocumentChunkingService,
    FormulaWithVector,
    ImageWithVector,
    TableWithVector,
    create_chunking_service,
)
from .document_processor import (
    DocumentProcessor,
    DocumentProcessorFactory,
    DocumentResult,
    FormulaData,
    ImageData,
    ProcessingFailedError,
    TableData,
    TextChunk,
    UnsupportedFileTypeError,
    document_processor_factory,
)
from .document_vectorization_service import (
    DocumentVectorizationError,
    DocumentVectorizationService,
    VectorizedDocument,
    create_document_vectorization_service,
)
from .file_storage import FileStorageError, FileStorageManager, file_storage_manager
from .formula_processor import FormulaProcessor, get_formula_processor
from .rag_service import RAGService, RAGServiceError, create_rag_service
from .service_manager import (
    DocumentProcessingService,
    document_processing_service,
    get_document_processing_service,
)
from .table_processor import TableProcessor, get_table_processor
from .vector_service import VectorService, VectorServiceError, create_vector_service
from .vector_storage_service import (
    VectorStorageError,
    VectorStorageService,
    create_vector_storage_service,
)

__all__ = [
    # Document processing
    "DocumentProcessor",
    "DocumentProcessorFactory",
    "DocumentResult",
    "TextChunk",
    "ImageData",
    "TableData",
    "FormulaData",
    "document_processor_factory",
    "UnsupportedFileTypeError",
    "ProcessingFailedError",
    # File storage
    "FileStorageManager",
    "file_storage_manager",
    "FileStorageError",
    # Vector service
    "VectorService",
    "create_vector_service",
    "VectorServiceError",
    # Chunking service
    "DocumentChunkingService",
    "ChunkWithVector",
    "ImageWithVector",
    "TableWithVector",
    "FormulaWithVector",
    "ChunkingServiceError",
    "create_chunking_service",
    # Vectorization service
    "DocumentVectorizationService",
    "VectorizedDocument",
    "DocumentVectorizationError",
    "create_document_vectorization_service",
    # Service management
    "DocumentProcessingService",
    "document_processing_service",
    "get_document_processing_service",
    # Table and formula processing
    "TableProcessor",
    "get_table_processor",
    "FormulaProcessor",
    "get_formula_processor",
    # Vector storage and RAG
    "VectorStorageService",
    "VectorStorageError",
    "create_vector_storage_service",
    "RAGService",
    "RAGServiceError",
    "create_rag_service",
]
