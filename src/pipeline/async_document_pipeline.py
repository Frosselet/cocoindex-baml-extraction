"""
Async Document Processing Pipeline for AWS Lambda with aggressive timeouts.
"""
import asyncio
import logging
import time
from pathlib import Path
from typing import Optional

from src.models.types import ProcessingContext, EmbeddingContext
from src.steps.pdf_sanitization import sanitize_pdf_step
from src.steps.pdf_to_markdown import pdf_to_markdown_step
from src.steps.cocoindex_embedding import cocoindex_embedding_step
from src.steps.async_baml_operations import (
    async_detect_orientation,
    async_extract_shipping_data,
    async_process_document_steps,
    LambdaTimeoutError
)

logger = logging.getLogger(__name__)

class AsyncDocumentProcessingPipeline:
    """
    Async document processing pipeline optimized for AWS Lambda.

    Implements aggressive timeouts and concurrent processing to stay within
    the 15-minute Lambda timeout constraint.
    """

    def __init__(self, max_total_time: float = 780.0):  # 13 minutes max
        """
        Initialize async pipeline.

        Args:
            max_total_time: Maximum total processing time in seconds
        """
        self.max_total_time = max_total_time
        self.logger = logging.getLogger(__name__)

    async def process_document_async(self, pdf_path: Path) -> Optional[ProcessingContext]:
        """
        Process a single document asynchronously with timeouts.

        Args:
            pdf_path: Path to the PDF file to process

        Returns:
            ProcessingContext with all pipeline results or None if failed
        """
        start_time = time.time()

        try:
            self.logger.info(f"Starting async processing: {pdf_path.name}")

            # Step 1: PDF Sanitization (sync, usually fast)
            elapsed = time.time() - start_time
            if elapsed > self.max_total_time * 0.1:  # 10% budget
                raise LambdaTimeoutError(f"Sanitization timeout after {elapsed:.1f}s")

            self.logger.info("Step 1/5: PDF sanitization...")
            sanitized_pdf = Path(sanitize_pdf_step(str(pdf_path)))

            # Step 2: PDF to Markdown (sync, can be slow)
            elapsed = time.time() - start_time
            if elapsed > self.max_total_time * 0.3:  # 30% budget
                raise LambdaTimeoutError(f"Markdown conversion timeout after {elapsed:.1f}s")

            self.logger.info("Step 2/5: PDF to markdown conversion...")
            markdown_content = pdf_to_markdown_step(sanitized_pdf or pdf_path)

            if not markdown_content:
                self.logger.error("No markdown content generated")
                return None

            # Step 3: CocoIndex Embedding (sync, fast)
            elapsed = time.time() - start_time
            if elapsed > self.max_total_time * 0.4:  # 40% budget
                raise LambdaTimeoutError(f"Embedding timeout after {elapsed:.1f}s")

            self.logger.info("Step 3/5: CocoIndex embedding...")
            embedding_context = cocoindex_embedding_step(markdown_content, pdf_path.stem)

            if not embedding_context:
                self.logger.error("No embedding context generated")
                return None

            # Steps 4-5: Async BAML operations (orientation + extraction)
            elapsed = time.time() - start_time
            remaining_time = self.max_total_time - elapsed - 30.0  # 30s buffer

            if remaining_time < 60.0:
                self.logger.warning(f"Very little time remaining ({remaining_time:.1f}s) for BAML operations")
                remaining_time = max(60.0, remaining_time)  # At least 1 minute

            self.logger.info("Steps 4-5/5: Async BAML operations (orientation + extraction)...")

            # Use async processing for orientation and extraction
            orientation, shipping_document = await async_process_document_steps(
                orientation_content=markdown_content[:10000],  # First 10k chars for orientation
                embedding_context=embedding_context,
                markdown_content=markdown_content,
                max_total_time=remaining_time
            )

            # Create processing context
            context = ProcessingContext(
                source_file=pdf_path,
                sanitized_pdf=sanitized_pdf,
                markdown_content=markdown_content,
                orientation=orientation,
                embedding_context=embedding_context,
                shipping_document=shipping_document
            )

            total_time = time.time() - start_time
            self.logger.info(
                f"Async pipeline completed in {total_time:.1f}s: "
                f"{len(shipping_document.stem_entries) if shipping_document else 0} entries"
            )

            return context

        except LambdaTimeoutError as e:
            elapsed = time.time() - start_time
            self.logger.error(f"Lambda timeout in async pipeline after {elapsed:.1f}s: {e}")
            return None

        except Exception as e:
            elapsed = time.time() - start_time
            self.logger.error(f"Async pipeline failed after {elapsed:.1f}s: {e}")
            return None

    async def process_multiple_documents_async(
        self,
        pdf_paths: list[Path],
        max_concurrent: int = 2
    ) -> list[Optional[ProcessingContext]]:
        """
        Process multiple documents concurrently.

        Args:
            pdf_paths: List of PDF file paths to process
            max_concurrent: Maximum concurrent processing tasks

        Returns:
            List of ProcessingContext objects (or None for failures)
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_with_semaphore(pdf_path: Path):
            async with semaphore:
                return await self.process_document_async(pdf_path)

        self.logger.info(f"Processing {len(pdf_paths)} documents with max {max_concurrent} concurrent")

        # Process all documents concurrently
        tasks = [process_with_semaphore(path) for path in pdf_paths]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions in results
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.logger.error(f"Document {pdf_paths[i].name} failed: {result}")
                processed_results.append(None)
            else:
                processed_results.append(result)

        successful = len([r for r in processed_results if r is not None])
        self.logger.info(f"Async batch processing completed: {successful}/{len(pdf_paths)} successful")

        return processed_results

class LambdaAsyncDocumentPipeline(AsyncDocumentProcessingPipeline):
    """
    Specialized async pipeline for AWS Lambda with ultra-aggressive timeouts.
    """

    def __init__(self):
        # 12 minutes max to leave buffer for Lambda overhead
        super().__init__(max_total_time=720.0)

    async def lambda_process_document(self, pdf_path: Path) -> Optional[ProcessingContext]:
        """
        Lambda-optimized document processing with ultra-fast fallbacks.

        Args:
            pdf_path: Path to the PDF file to process

        Returns:
            ProcessingContext or None if processing fails
        """
        try:
            # Use even more aggressive timeouts for Lambda
            return await self.process_document_async(pdf_path)

        except Exception as e:
            self.logger.error(f"Lambda processing failed for {pdf_path.name}: {e}")
            return None

# Utility function for easy async processing
async def async_process_single_pdf(pdf_path: Path) -> Optional[ProcessingContext]:
    """
    Convenience function for processing a single PDF asynchronously.

    Args:
        pdf_path: Path to the PDF file

    Returns:
        ProcessingContext or None if failed
    """
    pipeline = AsyncDocumentProcessingPipeline()
    return await pipeline.process_document_async(pdf_path)

async def lambda_process_single_pdf(pdf_path: Path) -> Optional[ProcessingContext]:
    """
    Lambda-optimized convenience function for processing a single PDF.

    Args:
        pdf_path: Path to the PDF file

    Returns:
        ProcessingContext or None if failed
    """
    pipeline = LambdaAsyncDocumentPipeline()
    return await pipeline.lambda_process_document(pdf_path)