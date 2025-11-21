"""
Document processing pipeline orchestration.
Chains step functions to process PDFs through the complete workflow.
"""
import logging
import uuid
from pathlib import Path
from typing import Dict, Any, Optional

from src.models.types import ProcessingContext
from src.steps.pdf_sanitization import sanitize_pdf_step
from src.steps.pdf_to_markdown import pdf_to_markdown_step
from src.steps.orientation_detection import detect_orientation_step, validate_orientation_result
from src.steps.cocoindex_embedding import cocoindex_embedding_step, validate_embedding_context
from src.steps.baml_extraction import baml_extraction_step, validate_extraction_result
from src.steps.json_serialization import json_serialization_step, validate_json_result

logger = logging.getLogger(__name__)

class DocumentProcessingPipeline:
    """
    Document processing pipeline that chains step functions.
    """

    def __init__(self, flow_id: Optional[str] = None):
        """
        Initialize pipeline.

        Args:
            flow_id: Optional flow identifier for tracking
        """
        self.flow_id = flow_id or str(uuid.uuid4())
        logger.info(f"Initialized document processing pipeline (flow: {self.flow_id})")

    def process_document(self, pdf_path: str) -> Dict[str, Any]:
        """
        Process a single PDF document through the complete pipeline.

        Args:
            pdf_path: Path to the PDF file to process

        Returns:
            Dictionary containing the processing results

        Pipeline Steps:
        1. PDF sanitization (for Microsoft PDFs)
        2. PDF to markdown conversion
        3. BAML orientation detection
        4. CocoIndex chunking and embedding
        5. BAML data extraction with RAG
        6. JSON serialization
        """
        source_path = Path(pdf_path)
        if not source_path.exists():
            return self._create_error_result(pdf_path, f"File not found: {pdf_path}")

        logger.info(f"Starting document processing: {pdf_path} (flow: {self.flow_id})")

        # Initialize processing context
        context = ProcessingContext(source_file=source_path)

        try:
            # Step 1: PDF Sanitization
            context = self._sanitize_pdf(context)

            # Step 2: PDF to Markdown
            context = self._convert_to_markdown(context)

            # Step 3: Orientation Detection
            context = self._detect_orientation(context)

            # Step 4: CocoIndex Embedding
            context = self._create_embeddings(context)

            # Step 5: BAML Data Extraction
            context = self._extract_data(context)

            # Step 6: JSON Serialization
            result = self._serialize_results(context)

            logger.info(
                f"Pipeline completed successfully: {result.get('entries_extracted', 0)} "
                f"entries extracted (flow: {self.flow_id})"
            )

            return result

        except Exception as e:
            logger.error(f"Pipeline failed for {pdf_path} (flow: {self.flow_id}): {e}")
            return self._create_error_result(pdf_path, str(e))

    def _sanitize_pdf(self, context: ProcessingContext) -> ProcessingContext:
        """Step 1: PDF Sanitization"""
        logger.debug(f"Step 1: PDF sanitization (flow: {self.flow_id})")

        try:
            sanitized_path = sanitize_pdf_step(str(context.source_file))
            context.sanitized_pdf = Path(sanitized_path)
            logger.debug(f"PDF sanitized: {sanitized_path}")
        except Exception as e:
            logger.warning(f"PDF sanitization failed, using original: {e}")
            context.sanitized_pdf = context.source_file

        return context

    def _convert_to_markdown(self, context: ProcessingContext) -> ProcessingContext:
        """Step 2: PDF to Markdown Conversion"""
        logger.debug(f"Step 2: PDF to markdown conversion (flow: {self.flow_id})")

        try:
            pdf_path = context.sanitized_pdf or context.source_file
            markdown_content = pdf_to_markdown_step(str(pdf_path))
            context.markdown_content = markdown_content
            logger.debug(f"Markdown conversion completed: {len(markdown_content)} characters")
        except Exception as e:
            logger.error(f"Markdown conversion failed: {e}")
            raise ValueError(f"Failed to convert PDF to markdown: {e}")

        return context

    def _detect_orientation(self, context: ProcessingContext) -> ProcessingContext:
        """Step 3: Table Orientation Detection"""
        logger.debug(f"Step 3: Orientation detection (flow: {self.flow_id})")

        try:
            orientation = detect_orientation_step(context.markdown_content)
            if validate_orientation_result(orientation):
                context.orientation = orientation
                logger.debug(f"Orientation detected: {orientation.orientation} ({orientation.confidence:.2f})")
            else:
                raise ValueError("Invalid orientation detection result")
        except Exception as e:
            logger.error(f"Orientation detection failed: {e}")
            raise ValueError(f"Failed to detect table orientation: {e}")

        return context

    def _create_embeddings(self, context: ProcessingContext) -> ProcessingContext:
        """Step 4: CocoIndex Chunking and Embedding"""
        logger.debug(f"Step 4: CocoIndex embedding (flow: {self.flow_id})")

        try:
            embedding_context = cocoindex_embedding_step(context.markdown_content, self.flow_id)
            if validate_embedding_context(embedding_context):
                context.embedding_context = embedding_context
                logger.debug(f"Embeddings created: {len(embedding_context.chunks)} chunks")
            else:
                logger.warning("Embedding context validation failed, continuing with empty context")
                context.embedding_context = embedding_context  # Use even if validation failed
        except Exception as e:
            logger.error(f"Embedding creation failed: {e}")
            raise ValueError(f"Failed to create embeddings: {e}")

        return context

    def _extract_data(self, context: ProcessingContext) -> ProcessingContext:
        """Step 5: BAML Data Extraction with RAG"""
        logger.debug(f"Step 5: BAML data extraction (flow: {self.flow_id})")

        try:
            shipping_document = baml_extraction_step(
                context.orientation,
                context.embedding_context,
                context.markdown_content
            )

            if shipping_document and validate_extraction_result(shipping_document, self.flow_id):
                context.shipping_document = shipping_document
                logger.debug(f"Data extraction completed: {len(shipping_document.stem_entries)} entries")
            else:
                logger.warning("Data extraction returned no valid results")
                context.shipping_document = shipping_document  # Keep even if None

        except Exception as e:
            logger.error(f"Data extraction failed: {e}")
            # Don't raise here - we want to continue with empty data
            context.shipping_document = None

        return context

    def _serialize_results(self, context: ProcessingContext) -> Dict[str, Any]:
        """Step 6: JSON Serialization"""
        logger.debug(f"Step 6: JSON serialization (flow: {self.flow_id})")

        try:
            result = json_serialization_step(context)
            if validate_json_result(result):
                logger.debug("JSON serialization completed successfully")
            else:
                logger.warning("JSON result validation failed")

            # Add flow tracking
            result["flow_id"] = self.flow_id
            return result

        except Exception as e:
            logger.error(f"JSON serialization failed: {e}")
            return self._create_error_result(str(context.source_file), str(e))

    def _create_error_result(self, pdf_path: str, error_msg: str) -> Dict[str, Any]:
        """Create standardized error result"""
        return {
            "source_file": pdf_path,
            "processing_status": "error",
            "error": error_msg,
            "shipping_data": [],
            "entries_extracted": 0,
            "flow_id": self.flow_id
        }

def process_single_document(pdf_path: str, flow_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Convenience function to process a single document.

    Args:
        pdf_path: Path to the PDF file
        flow_id: Optional flow identifier

    Returns:
        Processing results dictionary
    """
    pipeline = DocumentProcessingPipeline(flow_id)
    return pipeline.process_document(pdf_path)

def process_multiple_documents(pdf_paths: list, flow_id_prefix: Optional[str] = None) -> list:
    """
    Process multiple documents in sequence.

    Args:
        pdf_paths: List of PDF file paths
        flow_id_prefix: Optional prefix for flow identifiers

    Returns:
        List of processing results
    """
    results = []
    base_prefix = flow_id_prefix or "multi"

    for i, pdf_path in enumerate(pdf_paths):
        flow_id = f"{base_prefix}_{i+1:03d}"
        result = process_single_document(pdf_path, flow_id)
        results.append(result)

    return results