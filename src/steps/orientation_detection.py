"""
BAML-based table orientation detection step function.
"""
import logging
import time
import random
from src.models.types import TableOrientation, LLMMetadata
from baml_client.sync_client import b as baml_sync_client

logger = logging.getLogger(__name__)

def _retry_with_exponential_backoff(func, target_model="gpt-4o", fallback_models=None, max_retries=3, base_delay=1.0):
    """
    Retry a function with exponential backoff for rate limit errors.

    Args:
        func: Function to retry
        target_model: Target LLM model
        fallback_models: List of fallback models
        max_retries: Maximum number of retries
        base_delay: Base delay in seconds

    Returns:
        Tuple of (function result, LLMMetadata)
    """
    if fallback_models is None:
        fallback_models = ["gpt-4o-mini", "gpt-3.5-turbo"]

    last_exception = None
    used_model = target_model
    fallback_reason = None

    for attempt in range(max_retries + 1):
        try:
            result = func()
            # Create metadata for successful call
            metadata = LLMMetadata(
                llm_model_used=used_model,
                targeted_llm_model=target_model,
                fallback_llm_models=fallback_models,
                fallback_reason=fallback_reason
            )
            return result, metadata
        except Exception as e:
            last_exception = e
            error_str = str(e).lower()

            # Check if it's a rate limit error (429)
            if ("rate limit" in error_str or "429" in error_str or "too many requests" in error_str):
                if attempt < max_retries:
                    # Calculate delay with exponential backoff and jitter
                    delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                    fallback_reason = f"Rate limit exceeded on attempt {attempt + 1}, retried after {delay:.2f}s"
                    logger.warning(f"Rate limit hit, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1})")
                    time.sleep(delay)
                    continue
                else:
                    fallback_reason = f"Max retries exceeded for rate limit error after {max_retries + 1} attempts"
                    logger.error(f"Max retries exceeded for rate limit error: {e}")
                    break
            else:
                # For non-rate-limit errors, don't retry
                fallback_reason = f"Non-rate-limit error: {str(e)}"
                logger.error(f"Non-rate-limit error occurred: {e}")
                break

    # If we get here, all retries failed
    metadata = LLMMetadata(
        llm_model_used="none",
        targeted_llm_model=target_model,
        fallback_llm_models=fallback_models,
        fallback_reason=fallback_reason
    )
    raise last_exception

def detect_orientation_step(markdown_content: str) -> TableOrientation:
    """
    Detect table orientation using BAML.

    Args:
        markdown_content: Markdown content from PDF conversion

    Returns:
        TableOrientation object with detection results

    Raises:
        ValueError: If orientation cannot be detected
    """
    try:
        if not markdown_content or not markdown_content.strip():
            raise ValueError("Empty markdown content provided")

        # Use BAML to detect orientation with retry logic
        logger.info("Starting BAML orientation detection...")

        def _baml_detect_orientation():
            return baml_sync_client.DetectTableOrientation(markdown_content, filename="document")

        orientation_result, llm_metadata = _retry_with_exponential_backoff(
            _baml_detect_orientation,
            target_model="gpt-4o",
            fallback_models=["gpt-4o-mini", "gpt-3.5-turbo"],
            max_retries=3,
            base_delay=2.0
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

        logger.info(
            f"Orientation detected: {table_orientation.orientation} "
            f"(confidence: {table_orientation.confidence:.2f})"
        )

        return table_orientation

    except Exception as e:
        logger.error(f"Failed to detect orientation: {e}")

        # Return fallback orientation with metadata
        fallback_metadata = LLMMetadata(
            llm_model_used="fallback",
            targeted_llm_model="gpt-4o",
            fallback_llm_models=["gpt-4o-mini", "gpt-3.5-turbo"],
            fallback_reason=f"Failed to detect orientation: {str(e)}"
        )

        fallback = TableOrientation(
            orientation="rows",  # Default to row-oriented
            confidence=0.5,
            reasoning=f"Failed to detect orientation, using fallback: {str(e)}",
            detected_patterns=[],
            llm_metadata=fallback_metadata
        )

        logger.warning(f"Using fallback orientation: {fallback.orientation}")
        return fallback

def validate_orientation_result(orientation: TableOrientation) -> bool:
    """
    Validate orientation detection result.

    Args:
        orientation: TableOrientation object to validate

    Returns:
        True if valid, False otherwise
    """
    if not orientation:
        return False

    # Check orientation value (case-insensitive)
    valid_orientations = ["rows", "columns", "ROWS", "COLUMNS"]
    if orientation.orientation not in valid_orientations:
        logger.warning(f"Invalid orientation value: {orientation.orientation}")
        return False

    # Check confidence range
    if not (0.0 <= orientation.confidence <= 1.0):
        logger.warning(f"Invalid confidence value: {orientation.confidence}")
        return False

    # Check reasoning is present
    if not orientation.reasoning or not orientation.reasoning.strip():
        logger.warning("Missing orientation reasoning")
        return False

    return True