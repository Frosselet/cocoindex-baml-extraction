"""
Async BAML operations with aggressive timeouts and fallbacks for AWS Lambda.
"""
import asyncio
import logging
import time
import random
from typing import Optional, Tuple, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from src.models.types import TableOrientation, LLMMetadata, ShippingStemDocument, EmbeddingContext
from baml_client.sync_client import b as baml_sync_client

logger = logging.getLogger(__name__)

class LambdaTimeoutError(Exception):
    """Raised when operation times out in Lambda context."""
    pass

async def _async_retry_with_aggressive_timeout(
    func,
    target_model: str = "gpt-4o",
    fallback_models: List[str] = None,
    max_retries: int = 1,  # Ultra-aggressive for Lambda
    base_delay: float = 0.3,  # Extremely fast
    timeout_seconds: float = 30.0,  # Very aggressive timeout
    model_timeout_cascade: bool = True  # Enable model timeout cascading
) -> Tuple[any, LLMMetadata]:
    """
    Async retry with aggressive timeouts for Lambda environment.

    Args:
        func: Function to retry
        target_model: Target LLM model
        fallback_models: List of fallback models
        max_retries: Maximum number of retries (reduced for speed)
        base_delay: Base delay in seconds (reduced for speed)
        timeout_seconds: Maximum timeout per attempt

    Returns:
        Tuple of (function result, LLMMetadata)

    Raises:
        LambdaTimeoutError: If all attempts fail or timeout
    """
    if fallback_models is None:
        fallback_models = ["gpt-4o-mini", "gpt-3.5-turbo"]

    last_exception = None
    used_model = target_model
    fallback_reason = None

    # Try target model first, then fallback models
    models_to_try = [target_model] + fallback_models

    for model_idx, current_model in enumerate(models_to_try):
        # Reduce timeout for each subsequent model to cascade faster
        if model_timeout_cascade and model_idx > 0:
            adjusted_timeout = max(15.0, timeout_seconds * (0.7 ** model_idx))  # Exponential reduction
        else:
            adjusted_timeout = timeout_seconds

        for attempt in range(max_retries + 1):
            try:
                logger.info(f"Attempting {current_model} (model {model_idx+1}/{len(models_to_try)}, attempt {attempt+1}/{max_retries+1}, timeout: {adjusted_timeout:.1f}s)")

                # Run with aggressive timeout
                start_time = time.time()

                # Execute function in thread pool with timeout
                loop = asyncio.get_event_loop()
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = loop.run_in_executor(executor, func)
                    try:
                        result = await asyncio.wait_for(future, timeout=adjusted_timeout)
                    except asyncio.TimeoutError:
                        duration = time.time() - start_time
                        fallback_reason = f"Timeout after {duration:.1f}s on {current_model} (attempt {attempt+1})"
                        logger.warning(f"Timeout: {current_model} took >{adjusted_timeout:.1f}s, trying next option")
                        # For timeout, immediately try next model
                        break

                # Success! Create metadata
                duration = time.time() - start_time
                metadata = LLMMetadata(
                    llm_model_used=current_model,
                    targeted_llm_model=target_model,
                    fallback_llm_models=fallback_models,
                    fallback_reason=fallback_reason
                )

                logger.info(f"Success: {current_model} completed in {duration:.1f}s")
                return result, metadata

            except Exception as e:
                last_exception = e
                error_str = str(e).lower()
                duration = time.time() - start_time

                # Handle rate limits with ultra-short delays
                if "rate limit" in error_str or "429" in error_str:
                    if attempt < max_retries:
                        delay = min(base_delay * (1.5 ** attempt), 1.0)  # Cap at 1 second
                        fallback_reason = f"Rate limit on {current_model}, retried after {delay:.1f}s"
                        logger.warning(f"Rate limit: {current_model}, retrying in {delay:.1f}s")
                        await asyncio.sleep(delay)
                        continue

                # For other errors, try next model immediately
                fallback_reason = f"Failed {current_model} after {duration:.1f}s: {str(e)[:100]}"
                logger.warning(f"Failed: {current_model} - {fallback_reason}")
                break  # Try next model

    # All models failed
    metadata = LLMMetadata(
        llm_model_used="none",
        targeted_llm_model=target_model,
        fallback_llm_models=fallback_models,
        fallback_reason=f"All models failed: {fallback_reason}"
    )

    logger.error(f"All models exhausted: {fallback_reason}")
    raise last_exception or LambdaTimeoutError("All models failed or timed out")

async def async_detect_orientation(markdown_content: str, timeout_seconds: float = 30.0) -> TableOrientation:
    """
    Async orientation detection with aggressive timeout.

    Args:
        markdown_content: Markdown content from PDF conversion
        timeout_seconds: Maximum timeout for the operation

    Returns:
        TableOrientation object with detection results

    Raises:
        LambdaTimeoutError: If operation times out
    """
    try:
        if not markdown_content or not markdown_content.strip():
            raise ValueError("Empty markdown content provided")

        logger.info("Starting async BAML orientation detection...")

        def _baml_detect_orientation():
            return baml_sync_client.DetectTableOrientation(markdown_content, filename="document")

        orientation_result, llm_metadata = await _async_retry_with_aggressive_timeout(
            _baml_detect_orientation,
            target_model="gpt-4o",
            fallback_models=["gpt-4o-mini", "gpt-3.5-turbo"],
            max_retries=1,  # Ultra-aggressive for Lambda
            base_delay=0.3,
            timeout_seconds=timeout_seconds,
            model_timeout_cascade=True
        )

        # Validate result
        if not orientation_result:
            raise ValueError("BAML returned empty orientation result")

        # Create TableOrientation object with LLM metadata
        table_orientation = TableOrientation(
            orientation=orientation_result.orientation,
            confidence=orientation_result.confidence,
            reasoning=orientation_result.reasoning,
            detected_patterns=orientation_result.detected_patterns or [],
            llm_metadata=llm_metadata
        )

        logger.info(f"Async orientation detected: {table_orientation.orientation} (confidence: {table_orientation.confidence:.2f})")
        return table_orientation

    except Exception as e:
        logger.error(f"Async orientation detection failed: {e}")

        # Return ultra-fast fallback
        fallback_metadata = LLMMetadata(
            llm_model_used="fallback",
            targeted_llm_model="gpt-4o",
            fallback_llm_models=["gpt-4o-mini", "gpt-3.5-turbo"],
            fallback_reason=f"Fast fallback due to: {str(e)}"
        )

        fallback = TableOrientation(
            orientation="rows",  # Default to row-oriented
            confidence=0.5,
            reasoning=f"Fast fallback orientation due to timeout/error: {str(e)}",
            detected_patterns=[],
            llm_metadata=fallback_metadata
        )

        logger.warning(f"Using fast fallback orientation: {fallback.orientation}")
        return fallback

async def async_extract_shipping_data(
    orientation: TableOrientation,
    embedding_context: EmbeddingContext,
    markdown_content: str,
    timeout_seconds: float = 60.0
) -> Optional[ShippingStemDocument]:
    """
    Async BAML extraction with aggressive timeout.

    Args:
        orientation: Table orientation detection result
        embedding_context: CocoIndex embedding context for RAG
        markdown_content: Original markdown content
        timeout_seconds: Maximum timeout for the operation

    Returns:
        ShippingStemDocument or None if extraction fails

    Raises:
        LambdaTimeoutError: If operation times out
    """
    try:
        if not orientation or not embedding_context:
            raise ValueError("Missing orientation or embedding context")

        logger.info(f"Starting async BAML extraction with orientation: {orientation.orientation}")

        def _baml_extract_shipping_data():
            return baml_sync_client.ExtractShippingData(
                document_text=markdown_content,
                document_title="Shipping Stem Document",
                table_orientation=orientation.orientation
            )

        extraction_result, llm_metadata = await _async_retry_with_aggressive_timeout(
            _baml_extract_shipping_data,
            target_model="gpt-4o",
            fallback_models=["gpt-4o-mini", "gpt-3.5-turbo"],
            max_retries=1,  # Ultra-aggressive for Lambda
            base_delay=0.3,
            timeout_seconds=timeout_seconds,
            model_timeout_cascade=True
        )

        if not extraction_result:
            logger.warning("BAML returned empty extraction result")
            return None

        # Convert BAML result to domain model with metadata
        from src.steps.baml_extraction import _convert_baml_result
        shipping_document = _convert_baml_result(extraction_result, embedding_context.flow_id, llm_metadata)

        if shipping_document:
            logger.info(f"Async BAML extraction successful: {len(shipping_document.stem_entries)} entries")
        else:
            logger.warning("Failed to convert async BAML result")

        return shipping_document

    except Exception as e:
        logger.error(f"Async BAML extraction failed: {e}")

        # For critical errors, raise; for minor issues, return None
        if "Missing orientation" in str(e) or "embedding context" in str(e):
            raise ValueError(f"Critical async extraction error: {e}")

        return None

async def async_process_document_steps(
    orientation_content: str,
    embedding_context: EmbeddingContext,
    markdown_content: str,
    max_total_time: float = 120.0  # 2 minutes max for both operations
) -> Tuple[Optional[TableOrientation], Optional[ShippingStemDocument]]:
    """
    Process orientation detection and BAML extraction concurrently with time limits.

    Args:
        orientation_content: Content for orientation detection
        embedding_context: Embedding context for extraction
        markdown_content: Full markdown content
        max_total_time: Maximum total time for both operations

    Returns:
        Tuple of (TableOrientation, ShippingStemDocument)
    """
    start_time = time.time()

    try:
        # Step 1: Orientation detection (faster, do first)
        orientation_timeout = min(30.0, max_total_time * 0.3)  # 30% of time
        orientation = await async_detect_orientation(orientation_content, orientation_timeout)

        # Step 2: BAML extraction with remaining time
        elapsed = time.time() - start_time
        remaining_time = max_total_time - elapsed - 5.0  # 5s buffer
        extraction_timeout = max(30.0, remaining_time)  # At least 30s

        if remaining_time <= 10.0:
            logger.warning(f"Very little time remaining ({remaining_time:.1f}s) for extraction")

        shipping_doc = await async_extract_shipping_data(
            orientation, embedding_context, markdown_content, extraction_timeout
        )

        total_time = time.time() - start_time
        logger.info(f"Async pipeline completed in {total_time:.1f}s")

        return orientation, shipping_doc

    except Exception as e:
        total_time = time.time() - start_time
        logger.error(f"Async pipeline failed after {total_time:.1f}s: {e}")
        raise

# Utility function for concurrent processing of multiple documents
async def process_multiple_documents_async(
    documents: List[Tuple[str, EmbeddingContext, str]],  # (orientation_content, embedding_context, markdown)
    max_concurrent: int = 3,  # Limit concurrency to avoid rate limits
    max_time_per_doc: float = 120.0
) -> List[Tuple[Optional[TableOrientation], Optional[ShippingStemDocument]]]:
    """
    Process multiple documents concurrently with controlled concurrency.

    Args:
        documents: List of (orientation_content, embedding_context, markdown_content) tuples
        max_concurrent: Maximum concurrent operations
        max_time_per_doc: Maximum time per document

    Returns:
        List of (TableOrientation, ShippingStemDocument) tuples
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    async def process_with_semaphore(doc_data):
        async with semaphore:
            orientation_content, embedding_context, markdown_content = doc_data
            return await async_process_document_steps(
                orientation_content, embedding_context, markdown_content, max_time_per_doc
            )

    # Process all documents concurrently with controlled concurrency
    tasks = [process_with_semaphore(doc) for doc in documents]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Handle exceptions in results
    processed_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Document {i} failed: {result}")
            processed_results.append((None, None))
        else:
            processed_results.append(result)

    return processed_results