"""
Service initialization module.
Registers document processors and initializes services.
"""

import logging

from .document_processor import document_processor_factory
from .formula_processor import get_formula_processor
from .image_processor import get_image_processor
from .ocr_service import get_ocr_service
from .processors.docx_processor import DOCXProcessor
from .processors.excel_processor import ExcelProcessor
from .processors.html_processor import HTMLProcessor
from .processors.markdown_processor import MarkdownProcessor
from .processors.pdf_processor import PDFProcessor
from .processors.pptx_processor import PPTXProcessor
from .processors.rtf_processor import RTFProcessor
from .processors.text_processor import TextProcessor
from .table_processor import get_table_processor

logger = logging.getLogger(__name__)


def initialize_document_processors():
    """Initialize and register all document processors."""
    try:
        # Get shared services
        image_processor = get_image_processor()
        ocr_service = get_ocr_service()
        table_processor = get_table_processor()
        formula_processor = get_formula_processor()

        # Register text processor
        text_processor = TextProcessor()
        document_processor_factory.register_processor(text_processor)

        # Register PDF processor with OCR, table, and formula capabilities
        pdf_processor = PDFProcessor(
            image_processor=image_processor,
            ocr_service=ocr_service,
            table_processor=table_processor,
            formula_processor=formula_processor,
        )
        document_processor_factory.register_processor(pdf_processor)

        # Register DOCX processor with OCR, table, and formula capabilities
        docx_processor = DOCXProcessor(
            image_processor=image_processor,
            ocr_service=ocr_service,
            table_processor=table_processor,
            formula_processor=formula_processor,
        )
        document_processor_factory.register_processor(docx_processor)

        # Register Excel processor
        excel_processor = ExcelProcessor()
        document_processor_factory.register_processor(excel_processor)

        # Register PowerPoint processor
        pptx_processor = PPTXProcessor()
        document_processor_factory.register_processor(pptx_processor)

        # Register Markdown processor
        markdown_processor = MarkdownProcessor()
        document_processor_factory.register_processor(markdown_processor)

        # Register RTF processor
        rtf_processor = RTFProcessor()
        document_processor_factory.register_processor(rtf_processor)

        # Register HTML processor
        html_processor = HTMLProcessor()
        document_processor_factory.register_processor(html_processor)

        logger.info("Successfully initialized document processors")

        # Log supported file types
        supported_types = document_processor_factory.get_supported_extensions()
        logger.info(f"Supported file types: {supported_types}")

    except Exception as e:
        logger.error(f"Failed to initialize document processors: {e}")
        raise


def initialize_services():
    """Initialize all document processing services."""
    try:
        # Initialize document processors
        initialize_document_processors()

        # Import service manager to ensure it's initialized
        from .service_manager import document_processing_service

        # Get service status to verify everything is working
        status = document_processing_service.get_service_status()
        logger.info(f"Document processing service initialized: {status}")

    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        raise


# Auto-initialize when module is imported
initialize_services()
