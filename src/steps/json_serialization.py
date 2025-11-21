"""
JSON serialization step function for final output.
"""
import json
import logging
from typing import Dict, Any, Optional
from dataclasses import asdict
from src.models.types import ProcessingContext

logger = logging.getLogger(__name__)

def json_serialization_step(context: ProcessingContext) -> Dict[str, Any]:
    """
    Serialize processing results to JSON format.

    Args:
        context: ProcessingContext with all pipeline results

    Returns:
        Dictionary ready for JSON serialization

    Raises:
        ValueError: If serialization fails
    """
    try:
        if not context:
            raise ValueError("Empty processing context provided")

        logger.info(f"Starting JSON serialization for: {context.source_file}")

        # Build result structure
        result = {
            "source_file": str(context.source_file),
            "processing_metadata": {
                "sanitized_pdf": str(context.sanitized_pdf) if context.sanitized_pdf else None,
                "markdown_length": len(context.markdown_content) if context.markdown_content else 0,
                "orientation": _serialize_orientation(context.orientation) if context.orientation else None,
                "embedding_context": _serialize_embedding_context(context.embedding_context) if context.embedding_context else None
            },
            "shipping_data": _serialize_shipping_document(context.shipping_document) if context.shipping_document else [],
            "final_result": context.final_result or {}
        }

        # Add shipping document LLM metadata if available
        if context.shipping_document and hasattr(context.shipping_document, 'llm_metadata') and context.shipping_document.llm_metadata:
            if "processing_metadata" not in result:
                result["processing_metadata"] = {}
            result["processing_metadata"]["extraction_llm_metadata"] = _serialize_llm_metadata(context.shipping_document.llm_metadata)

        # Add processing status
        if context.shipping_document and context.shipping_document.stem_entries:
            result["processing_status"] = "success"
            result["entries_extracted"] = len(context.shipping_document.stem_entries)
        else:
            result["processing_status"] = "no_data_extracted"
            result["entries_extracted"] = 0

        logger.info(
            f"JSON serialization completed: {result['entries_extracted']} entries, "
            f"status: {result['processing_status']}"
        )

        return result

    except Exception as e:
        logger.error(f"JSON serialization failed for {context.source_file}: {e}")
        return {
            "source_file": str(context.source_file) if context and context.source_file else "unknown",
            "processing_status": "serialization_failed",
            "error": str(e),
            "shipping_data": [],
            "entries_extracted": 0
        }

def _serialize_orientation(orientation) -> Dict[str, Any]:
    """Serialize table orientation data."""
    if not orientation:
        return {}

    try:
        result = {
            "orientation": orientation.orientation,
            "confidence": orientation.confidence,
            "reasoning": orientation.reasoning,
            "detected_patterns": orientation.detected_patterns or []
        }

        # Add LLM metadata if available
        if hasattr(orientation, 'llm_metadata') and orientation.llm_metadata:
            result["llm_metadata"] = _serialize_llm_metadata(orientation.llm_metadata)

        return result
    except Exception as e:
        logger.warning(f"Failed to serialize orientation: {e}")
        return {}

def _serialize_embedding_context(embedding_context) -> Dict[str, Any]:
    """Serialize embedding context metadata."""
    if not embedding_context:
        return {}

    try:
        return {
            "flow_id": embedding_context.flow_id,
            "chunk_count": len(embedding_context.chunks),
            "embedding_count": len(embedding_context.embeddings),
            "metadata": embedding_context.metadata or {}
        }
    except Exception as e:
        logger.warning(f"Failed to serialize embedding context: {e}")
        return {}

def _serialize_llm_metadata(llm_metadata) -> Dict[str, Any]:
    """Serialize LLM metadata."""
    if not llm_metadata:
        return {}

    try:
        return {
            "llm_model_used": llm_metadata.llm_model_used,
            "targeted_llm_model": llm_metadata.targeted_llm_model,
            "fallback_llm_models": llm_metadata.fallback_llm_models or [],
            "fallback_reason": llm_metadata.fallback_reason
        }
    except Exception as e:
        logger.warning(f"Failed to serialize LLM metadata: {e}")
        return {}

def _serialize_shipping_document(shipping_document) -> list:
    """Serialize shipping document to list of entries."""
    if not shipping_document or not shipping_document.stem_entries:
        return []

    try:
        entries = []
        for entry in shipping_document.stem_entries:
            # Convert to dict, handling dataclass or object types
            if hasattr(entry, '__dict__'):
                entry_dict = entry.__dict__
            else:
                entry_dict = asdict(entry) if hasattr(entry, '__dataclass_fields__') else {}

            # Ensure all required fields are present
            serialized_entry = {
                "vessel_name": entry_dict.get("vessel_name", ""),
                "port_name": entry_dict.get("port_name", ""),
                "commodity": entry_dict.get("commodity", ""),
                "tonnage": entry_dict.get("tonnage", ""),
                "eta": entry_dict.get("eta", ""),
                "etd": entry_dict.get("etd", ""),
                "exporter": entry_dict.get("exporter", ""),
                "agent": entry_dict.get("agent", ""),
                "status": entry_dict.get("status", ""),
                "berth": entry_dict.get("berth", ""),
                "reference": entry_dict.get("reference", "")
            }

            entries.append(serialized_entry)

        logger.debug(f"Serialized {len(entries)} shipping entries")
        return entries

    except Exception as e:
        logger.error(f"Failed to serialize shipping document: {e}")
        return []

def save_json_result(result: Dict[str, Any], output_path: str) -> bool:
    """
    Save JSON result to file.

    Args:
        result: Dictionary to save as JSON
        output_path: Path to output JSON file

    Returns:
        True if successful, False otherwise
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        logger.info(f"JSON result saved to: {output_path}")
        return True

    except Exception as e:
        logger.error(f"Failed to save JSON to {output_path}: {e}")
        return False

def validate_json_result(result: Dict[str, Any]) -> bool:
    """
    Validate JSON serialization result.

    Args:
        result: Dictionary to validate

    Returns:
        True if valid, False otherwise
    """
    if not result:
        logger.warning("Empty JSON result")
        return False

    # Check required fields
    required_fields = ["source_file", "processing_status", "shipping_data"]
    for field in required_fields:
        if field not in result:
            logger.warning(f"Missing required field: {field}")
            return False

    # Check shipping_data structure
    shipping_data = result.get("shipping_data", [])
    if not isinstance(shipping_data, list):
        logger.warning("shipping_data should be a list")
        return False

    # Validate individual entries
    for i, entry in enumerate(shipping_data):
        if not isinstance(entry, dict):
            logger.warning(f"Entry {i} should be a dictionary")
            return False

        # Check for vessel_name (minimum required field)
        if not entry.get("vessel_name"):
            logger.debug(f"Entry {i} missing vessel_name")

    logger.debug(f"JSON validation passed: {len(shipping_data)} entries")
    return True