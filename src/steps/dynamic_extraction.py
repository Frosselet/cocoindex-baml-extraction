"""
Dynamic Data Extraction using User-Specified Schemas

This module handles document extraction using user-provided column specifications
through the BAML dynamic extraction pipeline.
"""

import logging
import asyncio
from typing import Optional, Dict, Any, List
from pathlib import Path

from baml_client import b as baml_client
from src.models.user_schema import UserSchema
from src.models.types import LLMMetadata

logger = logging.getLogger(__name__)


async def extract_with_user_schema_async(
    document_text: str,
    user_schema: UserSchema,
    document_title: Optional[str] = None,
    source_file: Optional[str] = None
) -> Dict[str, Any]:
    """
    Extract data from document using user-specified schema.

    Args:
        document_text: Markdown content from PDF conversion
        user_schema: User's column specifications
        document_title: Optional document title
        source_file: Optional source file path

    Returns:
        Dictionary with extracted data in standardized format
    """
    logger.info(f"Starting dynamic extraction with schema: {user_schema.schema_name}")
    logger.info(f"Schema has {len(user_schema.columns)} columns")

    try:
        # Convert user schema to BAML specifications
        column_specs = user_schema.to_baml_specifications()
        logger.debug(f"BAML column specifications:\n{column_specs}")

        # Call BAML dynamic extraction function (async)
        result = await baml_client.ExtractDynamicData(
            document_text=document_text,
            column_specifications=column_specs,
            document_title=document_title
        )

        logger.info(f"BAML extraction completed: {result.total_entries} entries found")

        # Convert BAML result to standardized format
        standardized_result = _convert_dynamic_result_to_standard_format(
            baml_result=result,
            user_schema=user_schema,
            source_file=source_file
        )

        logger.info(f"Dynamic extraction successful: {len(standardized_result['data'])} records extracted")
        return standardized_result

    except Exception as e:
        logger.error(f"Dynamic extraction failed: {e}")
        raise ValueError(f"Failed to extract data with user schema: {e}")


def extract_with_user_schema(
    document_text: str,
    user_schema: UserSchema,
    document_title: Optional[str] = None,
    source_file: Optional[str] = None
) -> Dict[str, Any]:
    """
    Sync wrapper for extract_with_user_schema_async.

    Args:
        document_text: Markdown content from PDF conversion
        user_schema: User's column specifications
        document_title: Optional document title
        source_file: Optional source file path

    Returns:
        Dictionary with extracted data in standardized format
    """
    return asyncio.run(extract_with_user_schema_async(
        document_text=document_text,
        user_schema=user_schema,
        document_title=document_title,
        source_file=source_file
    ))


def _convert_dynamic_result_to_standard_format(
    baml_result,
    user_schema: UserSchema,
    source_file: Optional[str] = None
) -> Dict[str, Any]:
    """
    Convert BAML dynamic extraction result to standardized output format.

    Args:
        baml_result: Result from BAML ExtractDynamicData function
        user_schema: User's schema specification
        source_file: Optional source file path

    Returns:
        Standardized dictionary format
    """
    # Extract metadata
    metadata = {
        "schema_name": user_schema.schema_name,
        "schema_description": user_schema.description,
        "document_title": getattr(baml_result, 'document_title', 'Unknown'),
        "document_source": getattr(baml_result, 'document_source', source_file or 'Unknown'),
        "total_entries": getattr(baml_result, 'total_entries', 0),
        "column_specifications": getattr(baml_result, 'column_specifications', ''),
        "requested_columns": [col.name for col in user_schema.columns],
        "extraction_timestamp": None  # Will be set by calling pipeline
    }

    # Extract data entries
    data_entries = []
    baml_entries = getattr(baml_result, 'data_entries', [])

    for entry in baml_entries:
        # Get the data_fields map from each entry
        data_fields = getattr(entry, 'data_fields', {})

        # Create standardized record with all requested columns
        record = {}
        for col_spec in user_schema.columns:
            col_name = col_spec.name
            raw_value = data_fields.get(col_name, "")

            # Apply basic type conversion/validation
            processed_value = _process_field_value(raw_value, col_spec)
            record[col_name] = processed_value

        data_entries.append(record)

    return {
        "metadata": metadata,
        "schema": user_schema.to_dict(),
        "data": data_entries,
        "summary": {
            "total_records": len(data_entries),
            "successful_extractions": len([r for r in data_entries if any(v.strip() for v in r.values() if v)]),
            "empty_records": len([r for r in data_entries if all(not v.strip() for v in r.values() if v)])
        }
    }


def _process_field_value(raw_value: str, col_spec) -> str:
    """
    Apply basic processing to field values based on column type.

    Args:
        raw_value: Raw extracted value
        col_spec: Column specification

    Returns:
        Processed value as string
    """
    if not raw_value or not raw_value.strip():
        return ""

    value = raw_value.strip()

    # Apply basic transformations based on column type
    from src.models.user_schema import ColumnType

    if col_spec.type == ColumnType.NUMBER or col_spec.type == ColumnType.CURRENCY:
        # Clean up numeric values - remove commas, currency symbols
        import re
        cleaned = re.sub(r'[,$€£¥]', '', value)
        cleaned = re.sub(r'[^\d.,+-]', '', cleaned)
        return cleaned

    elif col_spec.type == ColumnType.INTEGER:
        # Extract just the integer part
        import re
        match = re.search(r'\d+', value.replace(',', ''))
        return match.group(0) if match else value

    elif col_spec.type == ColumnType.EMAIL:
        # Basic email extraction
        import re
        email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', value)
        return email_match.group(0) if email_match else value

    elif col_spec.type == ColumnType.PHONE:
        # Basic phone number cleaning
        import re
        phone_digits = re.sub(r'[^\d\-\+\(\)\s]', '', value)
        return phone_digits.strip()

    elif col_spec.type == ColumnType.URL:
        # Basic URL validation
        if value.startswith(('http://', 'https://', 'www.')):
            return value
        elif '.' in value and ' ' not in value:
            return f"https://{value}"
        else:
            return value

    else:
        # Default: return as-is for STRING, DATE, TEXT, BOOLEAN
        return value


def create_extraction_summary(
    extraction_results: List[Dict[str, Any]],
    total_processing_time: float = 0.0
) -> Dict[str, Any]:
    """
    Create a summary of multiple extraction results.

    Args:
        extraction_results: List of extraction results from extract_with_user_schema
        total_processing_time: Total processing time in seconds

    Returns:
        Summary dictionary
    """
    if not extraction_results:
        return {"error": "No extraction results provided"}

    total_records = sum(result["summary"]["total_records"] for result in extraction_results)
    successful_extractions = sum(result["summary"]["successful_extractions"] for result in extraction_results)

    schemas_used = list(set(result["metadata"]["schema_name"] for result in extraction_results))
    documents_processed = len(extraction_results)

    return {
        "extraction_summary": {
            "documents_processed": documents_processed,
            "schemas_used": schemas_used,
            "total_records_extracted": total_records,
            "successful_extractions": successful_extractions,
            "success_rate": (successful_extractions / total_records * 100) if total_records > 0 else 0,
            "total_processing_time_seconds": total_processing_time,
            "average_time_per_document": total_processing_time / documents_processed if documents_processed > 0 else 0
        },
        "document_results": [
            {
                "document": result["metadata"]["document_source"],
                "schema": result["metadata"]["schema_name"],
                "records_found": result["summary"]["total_records"],
                "successful_records": result["summary"]["successful_extractions"]
            }
            for result in extraction_results
        ]
    }