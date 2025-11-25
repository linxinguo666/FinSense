"""
Service manager for coordinating document processing services.
Provides a unified interface for all document processing operations.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from .chunking_service import DocumentChunkingService, create_chunking_service
from .citation_service import CitationService, create_citation_service
from .document_processor import (
    DocumentProcessor,
    DocumentProcessorFactory,
    DocumentResult,
    ProcessingFailedError,
    UnsupportedFileTypeError,
    document_processor_factory,
)
from .document_vectorization_service import (
    DocumentVectorizationError,
    DocumentVectorizationService,
    create_document_vectorization_service,
)
from .file_storage import FileStorageError, FileStorageManager, file_storage_manager
from .image_processor import ImageProcessor, get_image_processor
from .ocr_service import OCRService, get_ocr_service
from .rag_service import RAGService, create_rag_service
from .vector_service import VectorService, VectorServiceError, create_vector_service
from .vector_storage_service import VectorStorageService, create_vector_storage_service

logger = logging.getLogger(__name__)


class DocumentProcessingService:
    """
    Main service class that coordinates document processing operations.
    Integrates file storage, document processing, and vector generation.
    """

    def __init__(
        self,
        file_storage: Optional[FileStorageManager] = None,
        vector_service: Optional[VectorService] = None,
        processor_factory: Optional[DocumentProcessorFactory] = None,
        image_processor: Optional[ImageProcessor] = None,
        ocr_service: Optional[OCRService] = None,
        chunking_service: Optional[DocumentChunkingService] = None,
        vectorization_service: Optional[DocumentVectorizationService] = None,
        vector_storage_service: Optional[VectorStorageService] = None,
        rag_service: Optional[RAGService] = None,
        citation_service: Optional[CitationService] = None,
    ):
        """
        Initialize the document processing service.

        Args:
            file_storage: File storage manager instance
            vector_service: Vector generation service instance
            processor_factory: Document processor factory instance
            image_processor: Image processing service instance
            ocr_service: OCR service instance
            chunking_service: Document chunking service instance
            vectorization_service: Document vectorization service instance
            vector_storage_service: Vector storage service instance
            rag_service: RAG service instance
            citation_service: Citation service instance
        """
        self.file_storage = file_storage or file_storage_manager

        # Initialize vector service with error handling
        if vector_service:
            self.vector_service = vector_service
        else:
            try:
                # 使用配置初始化本地向量服务
                from app.core.config import settings
                
                self.vector_service = create_vector_service(
                    model_name=settings.embedding_model,
                    device=settings.embedding_device,
                    use_fp16=settings.embedding_use_fp16,
                )
                logger.info("✓ Initialized local vector service with BGE model")
            except VectorServiceError as e:
                logger.warning(f"Failed to initialize vector service: {e}")
                self.vector_service = None

        self.processor_factory = processor_factory or document_processor_factory

        # Initialize image processing and OCR services
        self.image_processor = image_processor or get_image_processor()
        self.ocr_service = ocr_service or get_ocr_service()

        # Initialize chunking and vectorization services
        if chunking_service:
            self.chunking_service = chunking_service
        elif self.vector_service:
            try:
                self.chunking_service = create_chunking_service(self.vector_service)
            except Exception as e:
                logger.warning(f"Failed to initialize chunking service: {e}")
                self.chunking_service = None
        else:
            self.chunking_service = None

        if vectorization_service:
            self.vectorization_service = vectorization_service
        elif self.vector_service:
            try:
                self.vectorization_service = create_document_vectorization_service(
                    self.vector_service
                )
            except Exception as e:
                logger.warning(f"Failed to initialize vectorization service: {e}")
                self.vectorization_service = None
        else:
            self.vectorization_service = None

        # Initialize vector storage service
        if vector_storage_service:
            self.vector_storage_service = vector_storage_service
        elif self.vector_service:
            try:
                self.vector_storage_service = create_vector_storage_service(
                    self.vector_service
                )
            except Exception as e:
                logger.warning(f"Failed to initialize vector storage service: {e}")
                self.vector_storage_service = None
        else:
            self.vector_storage_service = None

        # Initialize RAG service
        if rag_service:
            self.rag_service = rag_service
        elif self.vector_storage_service:
            try:
                self.rag_service = create_rag_service(self.vector_storage_service)
            except Exception as e:
                logger.warning(f"Failed to initialize RAG service: {e}")
                self.rag_service = None
        else:
            self.rag_service = None

        # Initialize citation service
        if citation_service:
            self.citation_service = citation_service
        else:
            try:
                self.citation_service = create_citation_service()
            except Exception as e:
                logger.warning(f"Failed to initialize citation service: {e}")
                self.citation_service = None

        logger.info(
            "Initialized DocumentProcessingService with OCR, image processing, chunking, vectorization, vector storage, RAG, and citation services"
        )

    def get_supported_file_types(self) -> List[str]:
        """
        Get list of supported file extensions.

        Returns:
            List of supported file extensions (e.g., ['.pdf', '.docx'])
        """
        return self.processor_factory.get_supported_extensions()

    def is_file_supported(self, filename: str) -> bool:
        """
        Check if a file type is supported.

        Args:
            filename: Name of the file to check

        Returns:
            True if file type is supported, False otherwise
        """
        file_extension = Path(filename).suffix.lower()
        supported_extensions = self.get_supported_file_types()
        return file_extension in supported_extensions

    def save_uploaded_file(
        self, file_content: bytes, filename: str, session_id: str
    ) -> tuple:
        """
        Save an uploaded file to storage.

        Args:
            file_content: File content as bytes
            filename: Original filename
            session_id: Session ID for organization

        Returns:
            Tuple of (file_id, file_path)

        Raises:
            UnsupportedFileTypeError: If file type is not supported
            FileStorageError: If file storage fails
        """
        # Check if file type is supported
        if not self.is_file_supported(filename):
            raise UnsupportedFileTypeError(f"File type not supported: {filename}")

        try:
            file_id, file_path = self.file_storage.save_uploaded_file(
                file_content, filename, session_id
            )
            logger.info(f"Saved uploaded file: {filename} with ID: {file_id}")
            return file_id, file_path

        except Exception as e:
            logger.error(f"Failed to save uploaded file: {e}")
            raise FileStorageError(f"Failed to save file: {e}")

    def process_document(self, file_path: str, session_id: str) -> DocumentResult:
        """
        Process a document and extract all content.

        Args:
            file_path: Path to the document file
            session_id: Session ID for organization

        Returns:
            DocumentResult containing extracted content

        Raises:
            UnsupportedFileTypeError: If no processor can handle the file
            ProcessingFailedError: If document processing fails
        """
        try:
            # Get appropriate processor
            processor = self.processor_factory.get_processor(file_path)
            if not processor:
                raise UnsupportedFileTypeError(
                    f"No processor available for file: {file_path}"
                )

            # Process the document
            logger.info(f"Processing document: {file_path}")
            result = processor.process_document(file_path)

            # Save extracted images to storage
            for image in result.images:
                if hasattr(image, "image_data") and image.image_data:
                    # Save image data to file storage
                    image_path = self.file_storage.save_extracted_image(
                        image.image_data,
                        Path(file_path).stem,  # Use filename as document_id
                        f"img_{image.page_number}_{len(result.images)}",
                        session_id,
                    )
                    image.image_path = image_path

            logger.info(f"Successfully processed document: {file_path}")
            return result

        except UnsupportedFileTypeError:
            raise
        except Exception as e:
            logger.error(f"Failed to process document {file_path}: {e}")
            raise ProcessingFailedError(f"Document processing failed: {e}")

    def generate_embeddings_for_chunks(
        self, text_chunks: List[str]
    ) -> List[List[float]]:
        """
        Generate embeddings for text chunks.

        Args:
            text_chunks: List of text chunks to generate embeddings for

        Returns:
            List of embedding vectors

        Raises:
            VectorServiceError: If embedding generation fails
        """
        if not self.vector_service:
            raise VectorServiceError("Vector service is not available")

        try:
            logger.info(f"Generating embeddings for {len(text_chunks)} text chunks")
            embeddings = self.vector_service.generate_embeddings_batch(text_chunks)
            logger.info(f"Successfully generated {len(embeddings)} embeddings")
            return embeddings

        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise VectorServiceError(f"Embedding generation failed: {e}")

    def generate_embedding_for_query(self, query: str) -> List[float]:
        """
        Generate embedding for a search query.

        Args:
            query: Search query text

        Returns:
            Embedding vector for the query

        Raises:
            VectorServiceError: If embedding generation fails
        """
        if not self.vector_service:
            raise VectorServiceError("Vector service is not available")

        try:
            logger.debug(f"Generating embedding for query: {query[:100]}...")
            embedding = self.vector_service.generate_embedding(query)
            return embedding

        except Exception as e:
            logger.error(f"Failed to generate query embedding: {e}")
            raise VectorServiceError(f"Query embedding generation failed: {e}")

    def cleanup_session_data(self, session_id: str) -> bool:
        """
        Clean up all data associated with a session.

        Args:
            session_id: Session ID to clean up

        Returns:
            True if cleanup was successful, False otherwise
        """
        try:
            success = self.file_storage.delete_session_files(session_id)
            if success:
                logger.info(f"Successfully cleaned up session data: {session_id}")
            else:
                logger.warning(f"Failed to clean up session data: {session_id}")
            return success

        except Exception as e:
            logger.error(f"Error during session cleanup: {e}")
            return False

    def cleanup_session_files(self, session_id: str) -> bool:
        """
        Clean up all files associated with a session.

        Args:
            session_id: Session ID to clean up

        Returns:
            True if cleanup was successful, False otherwise
        """
        return self.cleanup_session_data(session_id)

    def process_images_with_ocr(self, image_paths: List[str]) -> List[Dict[str, Any]]:
        """
        Process multiple images with OCR text extraction.

        Args:
            image_paths: List of image file paths

        Returns:
            List of processing results with OCR text
        """
        if not self.image_processor.is_available():
            logger.warning("Image processor is not available")
            return []

        try:
            results = self.image_processor.batch_process_images(image_paths)
            logger.info(f"Processed {len(image_paths)} images with OCR")
            return results

        except Exception as e:
            logger.error(f"Batch image processing failed: {e}")
            return []

    def extract_text_from_image(self, image_path: str) -> Optional[str]:
        """
        Extract text from a single image using OCR.

        Args:
            image_path: Path to the image file

        Returns:
            Extracted text or None if extraction fails
        """
        if not self.ocr_service.is_available():
            logger.warning("OCR service is not available")
            return None

        try:
            return self.ocr_service.extract_text_from_image(image_path)
        except Exception as e:
            logger.error(f"OCR text extraction failed for {image_path}: {e}")
            return None

    def cleanup_session_images(self, session_id: str) -> bool:
        """
        Clean up all images associated with a session.

        Args:
            session_id: Session ID to clean up

        Returns:
            True if cleanup was successful
        """
        try:
            # Clean up images using image processor
            image_cleanup = self.image_processor.cleanup_session_images(session_id)

            # Clean up files using file storage manager
            file_cleanup = self.file_storage.delete_session_files(session_id)

            success = image_cleanup and file_cleanup
            if success:
                logger.info(f"Successfully cleaned up all session data: {session_id}")
            else:
                logger.warning(f"Partial cleanup failure for session: {session_id}")

            return success

        except Exception as e:
            logger.error(f"Error during session cleanup: {e}")
            return False

    def process_and_vectorize_document(
        self,
        document_result: DocumentResult,
        document_id: str,
        session_id: str,
        filename: str,
        db_session,
    ) -> Dict[str, Any]:
        """
        Process document with intelligent chunking and vectorization.

        Args:
            document_result: Result from document processing
            document_id: Document ID
            session_id: Session ID
            filename: Original filename
            db_session: Database session

        Returns:
            Statistics about the vectorization process

        Raises:
            DocumentVectorizationError: If vectorization fails
        """
        if not self.vectorization_service:
            raise DocumentVectorizationError("Vectorization service is not available")

        try:
            logger.info(f"Starting document vectorization for {filename}")
            stats = self.vectorization_service.process_and_vectorize_document(
                document_result, document_id, session_id, filename, db_session
            )
            logger.info(f"Completed document vectorization for {filename}")
            return stats

        except Exception as e:
            logger.error(f"Failed to process and vectorize document {filename}: {e}")
            raise DocumentVectorizationError(f"Document vectorization failed: {e}")

    def chunk_and_vectorize_text(self, text_chunks: List) -> List:
        """
        Apply intelligent chunking and vectorization to text chunks.

        Args:
            text_chunks: List of text chunks from document processing

        Returns:
            List of chunks with their vector embeddings

        Raises:
            DocumentVectorizationError: If chunking/vectorization fails
        """
        if not self.chunking_service:
            raise DocumentVectorizationError("Chunking service is not available")

        try:
            return self.chunking_service.chunk_and_vectorize_text(text_chunks)
        except Exception as e:
            logger.error(f"Failed to chunk and vectorize text: {e}")
            raise DocumentVectorizationError(
                f"Text chunking and vectorization failed: {e}"
            )

    def vectorize_multimodal_content(
        self, images: List = None, tables: List = None, formulas: List = None
    ) -> Dict[str, List]:
        """
        Vectorize multimodal content (images, tables, formulas).

        Args:
            images: List of image data with OCR text
            tables: List of table data
            formulas: List of formula data

        Returns:
            Dictionary with vectorized content by type

        Raises:
            DocumentVectorizationError: If vectorization fails
        """
        if not self.chunking_service:
            raise DocumentVectorizationError("Chunking service is not available")

        try:
            results = {}

            if images:
                results["images"] = self.chunking_service.vectorize_ocr_text(images)

            if tables:
                results["tables"] = self.chunking_service.vectorize_table_data(tables)

            if formulas:
                results["formulas"] = self.chunking_service.vectorize_formula_data(
                    formulas
                )

            return results

        except Exception as e:
            logger.error(f"Failed to vectorize multimodal content: {e}")
            raise DocumentVectorizationError(
                f"Multimodal content vectorization failed: {e}"
            )

    def get_chunking_stats(self) -> Optional[Dict[str, Any]]:
        """
        Get statistics about chunking configuration.

        Returns:
            Dictionary with chunking statistics or None if service unavailable
        """
        if not self.chunking_service:
            return None

        return self.chunking_service.get_chunking_stats()

    def get_service_status(self) -> Dict[str, Any]:
        """
        Get status information about all services.

        Returns:
            Dictionary containing service status information
        """
        status = {
            "supported_file_types": self.get_supported_file_types(),
            "registered_processors": len(self.processor_factory._processors),
            "storage_base_path": str(self.file_storage.base_path),
        }

        if self.vector_service:
            status["vector_service_stats"] = self.vector_service.get_cache_stats()
        else:
            status["vector_service_stats"] = {"status": "unavailable"}

        # Add image processing and OCR status
        status["image_processor_status"] = self.image_processor.get_service_status()
        status["ocr_service_status"] = self.ocr_service.get_service_info()

        # Add chunking and vectorization service status
        status["chunking_service_available"] = self.chunking_service is not None
        status["vectorization_service_available"] = (
            self.vectorization_service is not None
        )
        status["vector_storage_service_available"] = (
            self.vector_storage_service is not None
        )
        status["rag_service_available"] = self.rag_service is not None

        if self.chunking_service:
            status["chunking_stats"] = self.get_chunking_stats()

        return status

    async def store_document_vectors(
        self,
        db_session,
        document_id: str,
        session_id: str,
        text_chunks: List[Dict[str, Any]] = None,
        images: List[Dict[str, Any]] = None,
        tables: List[Dict[str, Any]] = None,
        formulas: List[Dict[str, Any]] = None,
    ) -> Dict[str, int]:
        """
        Store document content with vector embeddings.

        Args:
            db_session: Database session
            document_id: Document ID
            session_id: Session ID
            text_chunks: List of text chunk data
            images: List of image data
            tables: List of table data
            formulas: List of formula data

        Returns:
            Statistics about stored vectors

        Raises:
            VectorServiceError: If vector storage fails
        """
        if not self.vector_storage_service:
            raise VectorServiceError("Vector storage service is not available")

        try:
            stats = {"text_chunks": 0, "images": 0, "tables": 0, "formulas": 0}

            # Store text chunks with embeddings
            if text_chunks:
                chunks = (
                    await self.vector_storage_service.store_text_chunks_with_embeddings(
                        db_session, document_id, session_id, text_chunks
                    )
                )
                stats["text_chunks"] = len(chunks)

            # Store images with OCR embeddings
            if images:
                for image_data in images:
                    await self.vector_storage_service.store_image_with_ocr_embedding(
                        db_session, document_id, session_id, image_data
                    )
                stats["images"] = len(images)

            # Store tables with embeddings
            if tables:
                for table_data in tables:
                    await self.vector_storage_service.store_table_with_embedding(
                        db_session, document_id, session_id, table_data
                    )
                stats["tables"] = len(tables)

            # Store formulas with embeddings
            if formulas:
                for formula_data in formulas:
                    await self.vector_storage_service.store_formula_with_embedding(
                        db_session, document_id, session_id, formula_data
                    )
                stats["formulas"] = len(formulas)

            logger.info(f"Stored vectors for document {document_id}: {stats}")
            return stats

        except Exception as e:
            logger.error(f"Failed to store document vectors: {e}")
            raise VectorServiceError(f"Vector storage failed: {e}")

    async def search_documents(
        self,
        db_session,
        query: str,
        session_id: str,
        top_k: int = 10,
        content_types: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search documents using vector similarity.

        Args:
            db_session: Database session
            query: Search query
            session_id: Session ID
            top_k: Number of results to return
            content_types: Content types to search

        Returns:
            List of search results

        Raises:
            VectorServiceError: If search fails
        """
        if not self.vector_storage_service:
            raise VectorServiceError("Vector storage service is not available")

        try:
            results = await self.vector_storage_service.multi_modal_similarity_search(
                db_session, query, session_id, top_k, content_types
            )
            logger.info(f"Document search returned {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Document search failed: {e}")
            raise VectorServiceError(f"Document search failed: {e}")

    async def generate_rag_response(
        self,
        db_session,
        query: str,
        session_id: str,
        max_context_length: int = 4000,
        top_k: int = 5,
        use_multimodal: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        Generate RAG response based on document content.

        Args:
            db_session: Database session
            query: User query
            session_id: Session ID
            max_context_length: Maximum context length
            top_k: Number of documents to retrieve
            use_multimodal: Whether to use multimodal RAG

        Returns:
            RAG response or None if no relevant documents

        Raises:
            VectorServiceError: If RAG generation fails
        """
        if not self.rag_service:
            raise VectorServiceError("RAG service is not available")

        try:
            if use_multimodal:
                # 使用多模态RAG响应
                response = await self.rag_service.generate_multimodal_rag_response(
                    db_session, query, session_id, max_context_length, top_k
                )
            else:
                # 使用标准RAG响应
                response = await self.rag_service.generate_rag_response(
                    db_session,
                    query,
                    session_id,
                    max_context_length,
                    top_k,
                    use_llm=True,
                )

                if response:
                    response = {
                        "answer": response.answer,
                        "sources": [source.model_dump() for source in response.sources],
                    }

            if response:
                logger.info(
                    f"Generated RAG response with {len(response['sources'])} sources"
                )
                return response
            else:
                logger.info("No relevant documents found for RAG response")
                return None

        except Exception as e:
            logger.error(f"RAG response generation failed: {e}")
            raise VectorServiceError(f"RAG response generation failed: {e}")

    async def generate_multimodal_rag_response(
        self,
        db_session,
        query: str,
        session_id: str,
        max_context_length: int = 4000,
        top_k: int = 5,
        include_images: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        Generate multimodal RAG response including images, tables, and formulas.
        
        Args:
            db_session: Database session
            query: User query
            session_id: Session ID
            max_context_length: Maximum context length
            top_k: Number of documents to retrieve
            include_images: Whether to include images in response
            
        Returns:
            Multimodal RAG response or None if no relevant documents
            
        Raises:
            VectorServiceError: If RAG generation fails
        """
        if not self.rag_service:
            raise VectorServiceError("RAG service is not available")
            
        try:
            response = await self.rag_service.generate_multimodal_rag_response(
                db_session, query, session_id, max_context_length, top_k, include_images
            )
            
            if response:
                logger.info(
                    f"Generated multimodal RAG response with {len(response['sources'])} sources"
                )
                return response
            else:
                logger.info("No relevant documents found for multimodal RAG response")
                return None
                
        except Exception as e:
            logger.error(f"Multimodal RAG response generation failed: {e}")
            raise VectorServiceError(f"Multimodal RAG response generation failed: {e}")

    async def check_session_documents(self, db_session, session_id: str) -> bool:
        """
        Check if session has any documents available.

        Args:
            db_session: Database session
            session_id: Session ID

        Returns:
            True if documents are available
        """
        if not self.rag_service:
            return False

        try:
            return await self.rag_service.check_document_availability(
                db_session, session_id
            )
        except Exception as e:
            logger.error(f"Failed to check session documents: {e}")
            return False

    async def get_session_document_summary(
        self, db_session, session_id: str
    ) -> Dict[str, Any]:
        """
        Get summary of documents in session.

        Args:
            db_session: Database session
            session_id: Session ID

        Returns:
            Document summary information
        """
        if not self.rag_service:
            return {
                "total_documents": 0,
                "document_names": [],
                "content_statistics": {"text": 0, "image": 0, "table": 0, "formula": 0},
                "total_chunks": 0,
            }

        try:
            return await self.rag_service.get_document_summary(db_session, session_id)
        except Exception as e:
            logger.error(f"Failed to get document summary: {e}")
            return {
                "total_documents": 0,
                "document_names": [],
                "content_statistics": {"text": 0, "image": 0, "table": 0, "formula": 0},
                "total_chunks": 0,
            }

    async def delete_session_vectors(
        self, db_session, session_id: str
    ) -> Dict[str, int]:
        """
        Delete all vectors for a session.

        Args:
            db_session: Database session
            session_id: Session ID

        Returns:
            Deletion statistics
        """
        if not self.vector_storage_service:
            return {}

        try:
            stats = await self.vector_storage_service.delete_session_vectors(
                db_session, session_id
            )
            logger.info(f"Deleted session vectors: {stats}")
            return stats

        except Exception as e:
            logger.error(f"Failed to delete session vectors: {e}")
            return {}


# Global service instance
document_processing_service = DocumentProcessingService()


def get_document_processing_service() -> DocumentProcessingService:
    """
    Get the global document processing service instance.

    Returns:
        DocumentProcessingService instance
    """
    return document_processing_service
