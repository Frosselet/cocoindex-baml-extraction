"""
BAML-based data extraction step function with RAG context.
"""
import logging
import time
import random
from typing import Optional
from src.models.types import TableOrientation, EmbeddingContext, ShippingStemDocument, LLMMetadata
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

def baml_extraction_step(
    orientation: TableOrientation,
    embedding_context: EmbeddingContext,
    markdown_content: str
) -> Optional[ShippingStemDocument]:
    """
    Extract structured shipping data using BAML with RAG context.

    Args:
        orientation: Table orientation detection result
        embedding_context: CocoIndex embedding context for RAG
        markdown_content: Original markdown content

    Returns:
        ShippingStemDocument or None if extraction fails

    Raises:
        ValueError: If extraction process fails critically
    """
    try:
        if not orientation or not embedding_context:
            raise ValueError("Missing orientation or embedding context")

        logger.info(
            f"Starting BAML extraction with orientation: {orientation.orientation} "
            f"(flow: {embedding_context.flow_id})"
        )

        # Prepare RAG context
        rag_context = _prepare_rag_context(embedding_context)

        # Extract data using BAML with retry logic
        def _baml_extract_shipping_data():
            return baml_sync_client.ExtractShippingData(
                document_text=markdown_content,
                document_title="Shipping Stem Document",
                table_orientation=orientation.orientation
            )

        extraction_result, llm_metadata = _retry_with_exponential_backoff(
            _baml_extract_shipping_data,
            target_model="gpt-4o",
            fallback_models=["gpt-4o-mini", "gpt-3.5-turbo"],
            max_retries=3,
            base_delay=2.0
        )

        if not extraction_result:
            logger.warning("BAML returned empty extraction result")
            return None

        # Convert BAML result to domain model with metadata
        shipping_document = _convert_baml_result(extraction_result, embedding_context.flow_id, llm_metadata)

        if shipping_document:
            logger.info(
                f"BAML extraction successful: {len(shipping_document.stem_entries)} entries "
                f"(flow: {embedding_context.flow_id})"
            )
        else:
            logger.warning(f"Failed to convert BAML result (flow: {embedding_context.flow_id})")

        return shipping_document

    except Exception as e:
        logger.error(f"BAML extraction failed (flow: {embedding_context.flow_id}): {e}")

        # For critical errors, raise; for minor issues, return None
        if "Missing orientation" in str(e) or "embedding context" in str(e):
            raise ValueError(f"Critical extraction error: {e}")

        return None

def _prepare_rag_context(embedding_context: EmbeddingContext) -> str:
    """
    Prepare RAG context from embedding data.

    Args:
        embedding_context: CocoIndex embedding context

    Returns:
        Formatted RAG context string
    """
    if not embedding_context.chunks:
        logger.warning("No chunks available for RAG context")
        return ""

    # Take top chunks for context (limit to avoid token overflow)
    max_chunks = 10
    top_chunks = embedding_context.chunks[:max_chunks]

    # Format context
    context_parts = [
        "=== DOCUMENT CONTEXT ===",
        f"Flow ID: {embedding_context.flow_id}",
        f"Total Chunks: {len(embedding_context.chunks)}",
        f"Using Top {len(top_chunks)} Chunks:",
        ""
    ]

    for i, chunk in enumerate(top_chunks, 1):
        context_parts.extend([
            f"--- Chunk {i} ---",
            chunk.strip(),
            ""
        ])

    context_parts.extend([
        "=== END CONTEXT ===",
        ""
    ])

    return "\n".join(context_parts)

def _convert_baml_result(baml_result, flow_id: str, llm_metadata: LLMMetadata) -> Optional[ShippingStemDocument]:
    """
    Convert BAML extraction result to domain model.

    Args:
        baml_result: BAML extraction result object
        flow_id: Flow identifier for tracking
        llm_metadata: LLM model metadata from extraction

    Returns:
        ShippingStemDocument or None if conversion fails
    """
    try:
        # Extract entries
        stem_entries = []

        if hasattr(baml_result, 'stem_entries') and baml_result.stem_entries:
            for entry in baml_result.stem_entries:
                # Convert BAML entry to domain model
                from src.models.types import ShippingStemEntry

                stem_entry = ShippingStemEntry(
                    vessel_name=getattr(entry, 'vessel_name', ''),
                    port_name=getattr(entry, 'port_name', ''),
                    commodity=getattr(entry, 'commodity', ''),
                    tonnage=getattr(entry, 'tonnage', ''),
                    eta=getattr(entry, 'eta', ''),
                    etd=getattr(entry, 'etd', ''),
                    exporter=getattr(entry, 'exporter', ''),
                    agent=getattr(entry, 'agent', ''),
                    status=getattr(entry, 'status', ''),
                    berth=getattr(entry, 'berth', ''),
                    reference=getattr(entry, 'reference', '')
                )
                stem_entries.append(stem_entry)

        # Create shipping document
        document = ShippingStemDocument(
            document_title=getattr(baml_result, 'document_title', ''),
            stem_period=getattr(baml_result, 'stem_period', ''),
            port_authority=getattr(baml_result, 'port_authority', ''),
            total_entries=len(stem_entries),
            stem_entries=stem_entries,
            llm_metadata=llm_metadata
        )

        logger.debug(
            f"Converted BAML result: {document.total_entries} entries "
            f"(flow: {flow_id})"
        )

        return document

    except Exception as e:
        logger.error(f"Failed to convert BAML result (flow: {flow_id}): {e}")
        return None

def validate_extraction_result(document: ShippingStemDocument, flow_id: str) -> bool:
    """
    Validate extraction result.

    Args:
        document: ShippingStemDocument to validate
        flow_id: Flow identifier

    Returns:
        True if valid, False otherwise
    """
    if not document:
        logger.warning(f"Empty shipping document (flow: {flow_id})")
        return False

    # Check basic fields
    if not document.document_title:
        logger.warning(f"Missing document title (flow: {flow_id})")

    if not document.stem_entries:
        logger.warning(f"No stem entries found (flow: {flow_id})")
        return False

    # Validate individual entries
    valid_entries = 0
    for i, entry in enumerate(document.stem_entries):
        if entry.vessel_name and entry.vessel_name.strip():
            valid_entries += 1
        else:
            logger.debug(f"Entry {i} missing vessel name (flow: {flow_id})")

    if valid_entries == 0:
        logger.warning(f"No valid entries found (flow: {flow_id})")
        return False

    logger.debug(
        f"Validation passed: {valid_entries}/{len(document.stem_entries)} "
        f"valid entries (flow: {flow_id})"
    )

    return True