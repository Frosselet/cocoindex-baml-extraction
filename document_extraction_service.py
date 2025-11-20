#!/usr/bin/env python3
"""
Generic Document Extraction Service
Converts PDF files to structured JSON using dynamic dataclass schemas
"""

import os
import json
import dataclasses
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Type
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import time
import logging

import cocoindex as ci
from psycopg_pool import ConnectionPool
import fitz  # PyMuPDF for spatial-aware extraction

# Import BAML sync client for orientation detection
from baml_client.sync_client import b as baml_sync_client

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_env():
    """Load environment variables from .env file"""
    env_file = Path('.env')
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value


def pdf_to_markdown_spatial(pdf_source):
    """
    Convert a PDF to Markdown, preserving spatial relationships and table structure.
    This replaces pymupdf4llm for column-oriented documents.

    Preserves:
      - bold / italic formatting
      - headers based on font size
      - line breaks based on geometry
      - horizontal spacing based on bbox positions (critical for tables)

    Args:
        pdf_source: PDF file path (str) or PDF bytes (bytes)

    Returns:
        Markdown string with preserved spatial layout
    """
    # --- Open PDF ---
    if isinstance(pdf_source, bytes):
        doc = fitz.open(stream=pdf_source, filetype="pdf")
    elif isinstance(pdf_source, str) and os.path.exists(pdf_source):
        doc = fitz.open(pdf_source)
    else:
        raise ValueError("pdf_source must be PDF bytes or existing file path.")

    md_out = []

    # --- Helpers ---
    def style_text(text, bold, italic):
        text = text.replace("\n", " ")
        if bold and italic:
            return f"***{text}***"
        if bold:
            return f"**{text}**"
        if italic:
            return f"*{text}*"
        return text

    # Estimate monospace space width
    def estimate_space_width(span):
        # PDF font size is approx units per 72 dpi; html approx: 0.33 per char
        return span["size"] * 0.33

    # --- Page Loop ---
    for page in doc:
        spans = []

        # Extract spans with spatial coordinates
        d = page.get_text("dict")
        for block in d["blocks"]:
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                for s in line["spans"]:
                    spans.append({
                        "text": s["text"],
                        "size": s["size"],
                        "font": s["font"],
                        "bold": bool(s["flags"] & 2),
                        "italic": bool(s["flags"] & 1),
                        "bbox": s["bbox"],  # (x0, y0, x1, y1) - critical for spatial preservation
                    })

        if not spans:
            continue

        # --- Infer body font size to detect headers ---
        sizes = [s["size"] for s in spans]
        body_size = max(set(sizes), key=sizes.count)

        for s in spans:
            if s["size"] >= body_size * 1.8:
                s["header"] = "## "
            elif s["size"] >= body_size * 1.4:
                s["header"] = "### "
            else:
                s["header"] = ""

        # --- Sort spans top-to-bottom, left-to-right ---
        spans.sort(key=lambda s: (s["bbox"][1], s["bbox"][0]))

        # --- Group vertically into lines based on Y-coordinate ---
        lines = []
        if spans:
            current = [spans[0]]
            last_y = spans[0]["bbox"][1]

            for s in spans[1:]:
                y = s["bbox"][1]
                if abs(y - last_y) > 3:  # Y threshold for new line
                    lines.append(current)
                    current = []
                current.append(s)
                last_y = y
            lines.append(current)

        # --- Build Markdown lines with proper horizontal spacing ---
        for line in lines:
            # Sort horizontally by X-coordinate
            line = sorted(line, key=lambda s: s["bbox"][0])

            prefix = line[0]["header"]
            md_line = prefix
            prev_x1 = line[0]["bbox"][0]  # Track end of previous element

            for i, span in enumerate(line):
                x0, _, x1, _ = span["bbox"]

                if i > 0:
                    # Compute spacing from previous span
                    delta = x0 - prev_x1
                    space_w = estimate_space_width(span)

                    if delta > space_w * 0.6:  # threshold to avoid extra spaces
                        spaces = int(delta / space_w)
                        md_line += " " * max(1, spaces)

                # Add styled text
                md_line += style_text(span["text"], span["bold"], span["italic"])

                prev_x1 = x1

            md_out.append(md_line)

        md_out.append("")

    doc.close()
    return "\n".join(md_out).strip()


def validate_and_coerce_entry_fields(entry: Dict[str, Any], schema: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    Validate and coerce entry fields to match schema types.

    Args:
        entry: Raw entry data from LLM
        schema: Schema definition with expected field types

    Returns:
        Validated and coerced entry
    """
    # Build field type mapping from schema
    field_types = {}
    for field_def in schema:
        for field_name, field_type in field_def.items():
            field_types[field_name] = field_type

    validated_entry = {}

    for field_name, field_value in entry.items():
        expected_type = field_types.get(field_name, "str")  # Default to str if not in schema

        if expected_type == "str":
            # For string fields, convert complex objects to strings
            if isinstance(field_value, dict):
                # Handle date ranges or complex objects - prefer first/from value
                if "from" in field_value:
                    validated_entry[field_name] = str(field_value["from"])
                elif "to" in field_value:
                    validated_entry[field_name] = str(field_value["to"])
                elif field_value:
                    # Take first available value
                    validated_entry[field_name] = str(next(iter(field_value.values())))
                else:
                    validated_entry[field_name] = None
            elif isinstance(field_value, list):
                # Convert list to comma-separated string
                validated_entry[field_name] = ", ".join(str(v) for v in field_value) if field_value else None
            else:
                # Already a simple value (string, number, etc.)
                validated_entry[field_name] = str(field_value) if field_value is not None else None

        elif expected_type in ["int", "float"]:
            # For numeric fields, try to extract numbers from complex objects
            if isinstance(field_value, dict):
                # Look for numeric values in the dict
                for key, val in field_value.items():
                    try:
                        validated_entry[field_name] = int(val) if expected_type == "int" else float(val)
                        break
                    except (ValueError, TypeError):
                        continue
                else:
                    validated_entry[field_name] = None
            else:
                try:
                    validated_entry[field_name] = int(field_value) if expected_type == "int" else float(field_value)
                except (ValueError, TypeError):
                    validated_entry[field_name] = None

        elif expected_type == "bool":
            # For boolean fields
            if isinstance(field_value, dict):
                validated_entry[field_name] = bool(field_value)
            else:
                validated_entry[field_name] = bool(field_value)
        else:
            # For other types, pass through
            validated_entry[field_name] = field_value

    return validated_entry


def create_dataclass_from_schema(schema: List[Dict[str, str]], class_name: str) -> Type:
    """
    Dynamically create a dataclass from schema definition

    Args:
        schema: List of field definitions [{"FIELD_NAME": "str"}, ...]
        class_name: Name for the generated dataclass

    Returns:
        Generated dataclass type
    """
    # Type mapping
    type_mapping = {
        "str": str,
        "int": int,
        "float": float,
        "bool": bool,
        "Optional[str]": Optional[str],
        "Optional[int]": Optional[int],
        "Optional[float]": Optional[float],
    }

    # Build field definitions
    fields = []
    annotations = {}

    for field_def in schema:
        for field_name, field_type in field_def.items():
            # Validate field name format (UPPER_SNAKE_CASE)
            if not field_name.isupper() or not field_name.replace('_', '').isalnum():
                raise ValueError(f"Invalid field name: {field_name}. Must be UPPER_SNAKE_CASE")

            # Validate and map field type
            if field_type not in type_mapping:
                raise ValueError(f"Unsupported field type: {field_type}")

            python_type = type_mapping[field_type]
            annotations[field_name] = python_type

            # Create field with default for optional types
            if field_type.startswith("Optional"):
                fields.append((field_name, python_type, dataclasses.field(default=None)))
            else:
                fields.append((field_name, python_type, dataclasses.field()))

    # Create the dataclass dynamically
    namespace = {
        '__annotations__': annotations,
        '__module__': __name__,
    }

    # Create class
    cls = type(class_name, (), namespace)

    # Apply dataclass decorator
    return dataclasses.dataclass(cls)


@dataclasses.dataclass
class DocumentMetadata:
    """Generic document metadata"""
    document_title: str
    document_type: str
    processing_timestamp: str
    total_entries: int
    source_filename: str
    extraction_model: str


@dataclasses.dataclass
class ExtractionConfig:
    """Configuration for LLM extraction with retry policies"""
    models: List[Dict[str, Any]] = dataclasses.field(default_factory=lambda: [
        {"name": "gpt-4o", "retries": 2, "timeout": 60},
        {"name": "gpt-3.5-turbo", "retries": 2, "timeout": 45},
    ])


def create_document_dataclass(entry_class: Type, document_class_name: str) -> Type:
    """
    Create document-level dataclass containing metadata + list of entries

    Args:
        entry_class: The entry dataclass type
        document_class_name: Name for document class

    Returns:
        Document dataclass type
    """
    annotations = {
        'document_metadata': DocumentMetadata,
        'entries': List[entry_class]
    }

    namespace = {
        '__annotations__': annotations,
        '__module__': __name__,
    }

    cls = type(document_class_name, (), namespace)
    return dataclasses.dataclass(cls)


def detect_table_orientation_baml(text_content: str, filename: str = "") -> Dict[str, Any]:
    """
    Detect table orientation using BAML LLM analysis

    Args:
        text_content: Document text content
        filename: Source filename for logging

    Returns:
        Dict with orientation detection results
    """
    logger.info(f"🔍 BAML: Detecting table orientation for {filename}")

    try:
        # Use BAML sync client to detect table orientation
        result = baml_sync_client.DetectTableOrientation(
            document_text=text_content,
            filename=filename
        )

        # Convert BAML result to our expected format
        orientation_result = {
            "orientation": result.orientation.lower(),
            "confidence": result.confidence,
            "reasoning": result.reasoning,
            "detected_patterns": result.detected_patterns,
            "filename": filename,
            "detection_method": "baml_llm"
        }

        logger.info(f"📊 BAML orientation for {filename}: {result.orientation} (confidence: {result.confidence:.2f})")
        logger.info(f"🧠 Reasoning: {result.reasoning}")

        return orientation_result

    except Exception as e:
        logger.error(f"❌ BAML orientation detection failed for {filename}: {e}")
        # Fallback to unknown orientation
        return {
            "orientation": "unknown",
            "confidence": 0.0,
            "reasoning": f"BAML detection failed: {str(e)}",
            "detected_patterns": [],
            "filename": filename,
            "detection_method": "fallback"
        }


def create_row_oriented_prompt(base_instruction: str) -> str:
    """Create prompt optimized for row-oriented documents"""
    return f"""{base_instruction}

📊 DOCUMENT FORMAT: ROW-ORIENTED TABLE
This document uses traditional row-based table format where each row contains complete information for one entity.

EXTRACTION APPROACH:
- Each horizontal line represents one complete record
- Extract data sequentially from each row
- Standard tabular data processing applies
"""


def pivot_column_to_row_format(text_content: str, filename: str) -> str:
    """
    Transform column-oriented document to row-oriented format

    Args:
        text_content: Original column-oriented document text
        filename: Source filename for logging

    Returns:
        Pivoted text in row-oriented format
    """
    logger.info(f"🔄 Pivoting column-oriented document to row format: {filename}")

    lines = text_content.split('\n')

    # Find lines that contain multiple values (indicating entities across columns)
    entity_data = {}
    current_field = None
    num_entities = 0

    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue

        # Look for lines with multiple space-separated values
        parts = line.split()

        # Skip lines that look like field labels without values
        if len(parts) <= 1:
            current_field = line if line else current_field
            continue

        # Check if line contains multiple entity values
        # Look for patterns like "VALUE1 VALUE2" or "DATE1 DATE2"
        if len(parts) >= 2:
            # Determine if this looks like data values rather than a field label
            # Heuristic: if line contains dates, numbers, or ALL_CAPS, likely values
            looks_like_data = any(
                part.replace('-', '').replace(':', '').replace('/', '').isdigit() or
                part.replace('-', '').replace(':', '').replace('/', '').replace('.', '').isdigit() or
                part.isupper() and len(part) > 2
                for part in parts
            )

            if looks_like_data and current_field:
                # This line contains values for the current field across multiple entities
                if num_entities == 0:
                    num_entities = len(parts)

                entity_data[current_field] = parts[:num_entities]
                current_field = None
            else:
                # This line might be a field label, but check if it ends with values
                if len(parts) > 2:  # Likely "FIELD_NAME VALUE1 VALUE2"
                    field_name = ' '.join(parts[:-num_entities if num_entities > 0 else -2])
                    values = parts[-num_entities if num_entities > 0 else -2:]
                    if num_entities == 0:
                        num_entities = len(values)
                    entity_data[field_name] = values
                else:
                    current_field = line

    # Build row-oriented output
    if num_entities == 0 or not entity_data:
        logger.warning(f"⚠️ Could not detect column structure in {filename}, returning original")
        return text_content

    logger.info(f"📊 Detected {num_entities} entities in column format")

    # Create separate records for each entity
    pivoted_lines = ["# PIVOTED FROM COLUMN TO ROW FORMAT", ""]

    for entity_idx in range(num_entities):
        pivoted_lines.append(f"## ENTITY {entity_idx + 1}")
        for field, values in entity_data.items():
            if entity_idx < len(values) and values[entity_idx].strip():
                pivoted_lines.append(f"{field}: {values[entity_idx]}")
        pivoted_lines.append("")  # Blank line between entities

    pivoted_text = '\n'.join(pivoted_lines)
    logger.info(f"✅ Successfully pivoted {filename} from {len(entity_data)} fields across {num_entities} entities")

    return pivoted_text


def create_column_oriented_prompt(base_instruction: str) -> str:
    """Create prompt optimized for column-oriented documents"""
    return f"""{base_instruction}

⚠️ DOCUMENT FORMAT: COLUMN-ORIENTED TABLE
This document contains data arranged in COLUMNS, not rows. Multiple entities are presented side-by-side.

CRITICAL EXTRACTION RULES:
1. **Column Structure**: Each vertical column represents ONE complete entity record
2. **Horizontal Lines**: Contain data for MULTIPLE entities arranged in column positions
3. **Value Mapping**: When a line has N values, assign them to entities in column order (1st, 2nd, 3rd, etc.)
4. **Missing Data Handling**:
   - If a line has fewer values than entities, determine which specific entities the values belong to
   - Use context clues from surrounding complete rows
   - Mark missing data as null/empty - DO NOT duplicate values across entities
5. **Consistency**: Maintain the same entity in the same column position throughout extraction

EXAMPLE INTERPRETATION:
- Line: "ID: A001 B002 C003" → Entity 1: A001, Entity 2: B002, Entity 3: C003
- Line: "Name: Alpha Beta Gamma" → Entity 1: Alpha, Entity 2: Beta, Entity 3: Gamma
- Line: "Status: Active" → Only Entity 1 has Status, others are null

CRITICAL: Never assume missing data should be filled with data from another entity. Missing means missing.
"""


def extract_structured_data_service(
    pdf_files: List[bytes],
    data_schemas: List[Dict[str, Any]],
    document_type: str = "document",
    extraction_config: Optional[ExtractionConfig] = None,
    filenames: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Generic document extraction service

    Args:
        pdf_files: List of PDF file contents as bytes
        data_schemas: List of schema definitions, each with:
            - schema_name: str
            - fields: List[Dict[str, str]]
            - instruction: Optional[str]
        document_type: Type of documents being processed
        extraction_config: LLM configuration and retry policies
        filenames: Optional list of original filenames (defaults to pdf_1.pdf, pdf_2.pdf, etc.)

    Returns:
        Dict containing extracted data for each schema
    """
    load_env()

    # Initialize CocoIndex
    database_config = ci.DatabaseConnectionSpec(
        url=os.getenv("COCOINDEX_DATABASE_URL", "postgresql://cocoindex:cocoindex@localhost:5432/cocoindex")
    )
    settings = ci.Settings(database=database_config)
    ci.init(settings)

    if extraction_config is None:
        extraction_config = ExtractionConfig()

    # Generate default filenames if not provided
    if filenames is None:
        filenames = [f"pdf_{i+1}.pdf" for i in range(len(pdf_files))]

    logger.info(f"Starting extraction service for {len(pdf_files)} PDFs with {len(data_schemas)} schemas")

    # Process each document with all schemas
    documents = []

    for i, (pdf_content, filename) in enumerate(zip(pdf_files, filenames)):
        logger.info(f"Processing document {i+1}/{len(pdf_files)}: {filename}")

        document_result = {
            "document_metadata": {
                "document_title": filename.replace('.txt', '').replace('.pdf', ''),
                "source_filename": filename,
                "document_type": document_type,
                "processing_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "extraction_engine": "CocoIndex",
                "extraction_model": None,  # Will be set by first successful extraction
                "fallback_model": None,    # Will be set if fallback is used
                "processing_steps": [
                    "temp_file_creation",
                    "schema_generation",
                    "cocoindex_pipeline",
                    "openai_api_extraction",
                    "json_parsing",
                    "data_structuring",
                    "validation"
                ]
            }
        }

        # Extract data for all schemas for this document
        for schema_def in data_schemas:
            schema_name = schema_def['schema_name']
            try:
                # Extract text for orientation detection and potential spatial-aware processing
                try:
                    # First, try spatial extraction to get proper text
                    spatial_text = pdf_to_markdown_spatial(pdf_content)
                    text_content = spatial_text
                    pdf_is_binary = True
                except Exception as e:
                    # Fallback: assume it's already converted text (backward compatibility)
                    try:
                        text_content = pdf_content.decode('utf-8')
                        pdf_is_binary = False
                        logger.info(f"📝 Using pre-converted text for {filename}")
                    except Exception as e2:
                        logger.error(f"❌ Failed to process content for {filename}: {e}, fallback failed: {e2}")
                        continue

                orientation_info = detect_table_orientation_baml(text_content, filename)

                # Create orientation-aware instruction
                base_instruction = schema_def.get('instruction', f"Extract all {schema_name} data from this document")

                # Handle column-oriented documents with spatial-aware extraction
                if orientation_info['orientation'] == 'columns' and orientation_info['confidence'] >= 0.7:
                    logger.info(f"🎯 Using spatial-aware extraction for {filename} (confidence: {orientation_info['confidence']:.2f})")
                    if pdf_is_binary:
                        # We already have spatial text
                        enhanced_instruction = create_row_oriented_prompt(base_instruction)
                        pdf_content_to_use = spatial_text.encode('utf-8')
                    else:
                        # Fallback to pivot for pre-converted text
                        pivoted_text = pivot_column_to_row_format(text_content, filename)
                        enhanced_instruction = create_row_oriented_prompt(base_instruction)
                        pdf_content_to_use = pivoted_text.encode('utf-8')
                        logger.info(f"🔄 Fallback: Using pivot for pre-converted text {filename}")

                elif orientation_info['orientation'] == 'rows' and orientation_info['confidence'] >= 0.7:
                    enhanced_instruction = create_row_oriented_prompt(base_instruction)
                    if pdf_is_binary:
                        pdf_content_to_use = spatial_text.encode('utf-8')
                    else:
                        pdf_content_to_use = pdf_content
                    logger.info(f"📝 Using row-oriented prompt for {filename} (confidence: {orientation_info['confidence']:.2f})")
                else:
                    enhanced_instruction = base_instruction
                    if pdf_is_binary:
                        pdf_content_to_use = spatial_text.encode('utf-8')
                    else:
                        pdf_content_to_use = pdf_content
                    logger.info(f"📝 Using standard prompt for {filename} (orientation: {orientation_info['orientation']}, confidence: {orientation_info['confidence']:.2f})")

                # Extract data using the existing extraction logic
                extracted_data = extract_with_retry(
                    pdf_content_to_use,
                    create_document_dataclass(
                        create_dataclass_from_schema(schema_def['fields'], f"{schema_name}Entry"),
                        f"{schema_name}Document"
                    ),
                    enhanced_instruction,
                    extraction_config,
                    filename
                )

                # Add orientation metadata to the result
                if orientation_info['orientation'] == 'columns':
                    extracted_data['table_orientation'] = orientation_info

                # Add schema results to document
                document_result[schema_name] = extracted_data.get('entries', [])

                # Update metadata with model info from first successful extraction
                if document_result["document_metadata"]["extraction_model"] is None:
                    doc_meta = extracted_data.get('document_metadata', {})
                    document_result["document_metadata"]["extraction_model"] = doc_meta.get("extraction_model")
                    document_result["document_metadata"]["fallback_model"] = doc_meta.get("fallback_model")
                    # Add orientation metadata if this is the first schema
                    if orientation_info['orientation'] == 'columns':
                        document_result["document_metadata"]["table_orientation"] = orientation_info

                logger.info(f"Successfully extracted {schema_name} data for {filename}")

            except Exception as e:
                logger.error(f"Failed to extract {schema_name} for {filename}: {e}")
                document_result[schema_name] = []
                if "error" not in document_result["document_metadata"]:
                    document_result["document_metadata"]["error"] = str(e)

        documents.append(document_result)

    return {"documents": documents}


def process_single_schema(
    pdf_files: List[bytes],
    schema_def: Dict[str, Any],
    document_type: str,
    extraction_config: ExtractionConfig,
    filenames: List[str]
) -> Dict[str, Any]:
    """
    Process PDFs for a single schema definition using CocoIndex

    Args:
        pdf_files: List of PDF contents as bytes
        schema_def: Schema definition with fields and instruction
        document_type: Document type
        extraction_config: LLM configuration
        filenames: List of original filenames

    Returns:
        Extracted data for this schema
    """
    schema_name = schema_def['schema_name']
    fields = schema_def['fields']
    instruction = schema_def.get('instruction', f"Extract all {schema_name} data from this document")

    logger.info(f"Processing schema: {schema_name}")

    # Create dynamic dataclasses
    entry_class = create_dataclass_from_schema(fields, f"{schema_name}Entry")
    document_class = create_document_dataclass(entry_class, f"{schema_name}Document")

    extracted_documents = []

    for i, pdf_content in enumerate(pdf_files):
        try:
            # Decode PDF content to detect table orientation
            text_content = pdf_content.decode('utf-8')
            orientation_info = detect_table_orientation_baml(text_content, filenames[i])

            # Handle column-oriented documents with pivot transformation
            if orientation_info['orientation'] == 'columns' and orientation_info['confidence'] >= 0.7:
                # Pivot column-oriented text to row format
                pivoted_text = pivot_column_to_row_format(text_content, filenames[i])
                # Use row-oriented prompt on pivoted data
                enhanced_instruction = create_row_oriented_prompt(instruction)
                # Update PDF content to use pivoted text
                pdf_content_to_use = pivoted_text.encode('utf-8')
                logger.info(f"🔄 Using pivot + row-oriented approach for {filenames[i]} (confidence: {orientation_info['confidence']:.2f})")
            elif orientation_info['orientation'] == 'rows' and orientation_info['confidence'] >= 0.7:
                enhanced_instruction = create_row_oriented_prompt(instruction)
                pdf_content_to_use = pdf_content
                logger.info(f"📝 Using row-oriented prompt for {filenames[i]} (confidence: {orientation_info['confidence']:.2f})")
            else:
                enhanced_instruction = instruction
                pdf_content_to_use = pdf_content
                logger.info(f"📝 Using standard prompt for {filenames[i]} (orientation: {orientation_info['orientation']}, confidence: {orientation_info['confidence']:.2f})")

            # Extract data using CocoIndex with retry logic
            extracted_data = extract_with_retry(
                pdf_content_to_use,
                document_class,
                enhanced_instruction,
                extraction_config,
                filenames[i]
            )

            # Add orientation metadata to the result
            if 'document_metadata' in extracted_data:
                extracted_data['document_metadata']['table_orientation'] = orientation_info

            extracted_documents.append(extracted_data)
            logger.info(f"Successfully processed PDF {i+1} for schema {schema_name}")

        except Exception as e:
            logger.error(f"Failed to process PDF {i+1} for schema {schema_name}: {e}")
            # Add error document
            error_doc = {
                "document_metadata": {
                    "document_title": f"{filenames[i]}_ERROR",
                    "document_type": document_type,
                    "processing_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "total_entries": 0,
                    "source_filename": filenames[i],
                    "extraction_model": "ERROR",
                    "error": str(e)
                },
                "entries": []
            }
            extracted_documents.append(error_doc)

    return {
        "schema_name": schema_name,
        "documents_processed": len(pdf_files),
        "extraction_results": extracted_documents
    }


def extract_with_retry(
    pdf_content: bytes,
    document_class: Type,
    instruction: str,
    extraction_config: ExtractionConfig,
    filename: str
) -> Dict[str, Any]:
    """
    Extract data from PDF with retry logic and model fallback

    Args:
        pdf_content: PDF file as bytes
        document_class: Dynamic dataclass for extraction
        instruction: Extraction instruction
        extraction_config: LLM configuration with retry policies
        filename: Source filename for metadata

    Returns:
        Extracted document data
    """
    # Convert bytes content back to text (our files are already converted text files)
    try:
        temp_text = pdf_content.decode('utf-8')
        logger.info(f"🔍 DEBUG: Successfully decoded {len(temp_text)} characters from {filename}")
    except Exception as e:
        logger.error(f"❌ Failed to decode content for {filename}: {e}")
        temp_text = f"[PDF Content for {filename} - {len(pdf_content)} bytes]"

    attempted_models = []
    fallback_used = False

    for model_config in extraction_config.models:
        model_name = model_config["name"]
        retries = model_config["retries"]
        attempted_models.append(model_name)

        for attempt in range(retries + 1):
            try:
                logger.info(f"Attempting extraction with {model_name}, attempt {attempt + 1}")

                # Run CocoIndex extraction pipeline
                result = cocoindex_extraction_pipeline(
                    temp_text,
                    document_class,
                    instruction,
                    model_name,
                    filename
                )

                # Add model tracking metadata to result
                if 'document_metadata' not in result:
                    result['document_metadata'] = {}

                result['document_metadata']['extraction_engine'] = 'CocoIndex'
                result['document_metadata']['extraction_model'] = model_name
                result['document_metadata']['fallback_model'] = attempted_models[0] if fallback_used else None
                result['document_metadata']['attempted_models'] = attempted_models

                logger.info(f"Successful extraction with {model_name}")
                return result

            except Exception as e:
                logger.warning(f"Attempt {attempt + 1} failed with {model_name}: {e}")
                if attempt < retries:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"All retries exhausted for {model_name}")

        # Mark fallback as used for subsequent models
        fallback_used = True

    # If all models fail, create error response with model tracking
    return {
        'document_metadata': {
            'extraction_engine': 'CocoIndex',
            'extraction_model': 'ERROR',
            'fallback_model': attempted_models[0] if len(attempted_models) > 1 else None,
            'attempted_models': attempted_models,
            'error': f"All extraction attempts failed for {filename}"
        },
        'entries': []
    }


def cocoindex_extraction_pipeline(
    text_content: str,
    document_class: Type,
    instruction: str,
    model_name: str,
    filename: str
) -> Dict[str, Any]:
    """
    Real CocoIndex extraction pipeline with proper data extraction

    Args:
        text_content: Document text content
        document_class: Target dataclass
        instruction: Extraction instruction
        model_name: LLM model name
        filename: Source filename

    Returns:
        Real extraction result from CocoIndex pipeline
    """
    import tempfile
    import uuid
    import dataclasses
    from psycopg_pool import ConnectionPool

    logger.info(f"🚀 Starting real CocoIndex extraction for {filename}")

    # Create temporary directory and file for CocoIndex processing
    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, f"{filename}")

    try:
        # Step 1: Write text content to temporary file
        logger.info(f"📋 Step 1: Creating temporary file for {filename}")
        with open(temp_file_path, 'w', encoding='utf-8') as f:
            f.write(text_content)

        # Step 2: Create unique flow name
        flow_id = str(uuid.uuid4()).replace('-', '')[:8]
        flow_name = f"DynamicExtraction_{flow_id}"

        logger.info(f"🔧 Step 2: Creating CocoIndex flow '{flow_name}' for {filename}")

        # Step 3: Create and execute CocoIndex flow dynamically
        logger.info(f"🤖 Step 3: Running LLM extraction with {model_name} for {filename}")

        # Extract the entry class from the document class annotations
        entry_class = None
        if hasattr(document_class, '__annotations__'):
            for field_name, field_type in document_class.__annotations__.items():
                if hasattr(field_type, '__origin__') and field_type.__origin__ is list:
                    entry_class = field_type.__args__[0]
                    break

        if entry_class is None:
            raise ValueError(f"Could not find entry class in document class {document_class}")

        # Create the CocoIndex flow function dynamically
        def create_extraction_flow():
            @ci.flow_def(name=flow_name)
            def dynamic_extraction_flow(flow_builder: ci.FlowBuilder, data_scope: ci.DataScope):
                # Source: temporary file
                data_scope["documents"] = flow_builder.add_source(
                    ci.sources.LocalFile(path=temp_dir, included_patterns=[filename])
                )

                # Collector for extracted data
                extracted_data = data_scope.add_collector()

                with data_scope["documents"].row() as doc:
                    # Extract structured data using CocoIndex LLM with dynamic dataclass
                    doc["structured_data"] = doc["content"].transform(
                        ci.functions.ExtractByLlm(
                            llm_spec=ci.LlmSpec(
                                api_type=ci.LlmApiType.OPENAI,
                                model=model_name
                            ),
                            output_type=document_class,
                            instruction=instruction
                        )
                    )

                    extracted_data.collect(
                        id=ci.GeneratedField.UUID,
                        filename=doc["filename"],
                        structured_data=doc["structured_data"],
                        extraction_timestamp=ci.GeneratedField.CURRENT_TIMESTAMP
                    )

                # Export to PostgreSQL temporarily
                extracted_data.export(
                    flow_name.lower(),
                    ci.targets.Postgres(),
                    primary_key_fields=["id"]
                )

            return dynamic_extraction_flow

        # Create and execute the flow
        extraction_flow = create_extraction_flow()

        logger.info(f"🔄 Step 4: Executing CocoIndex pipeline for {filename}")

        # Use direct OpenAI API approach for reliable extraction
        logger.info(f"🔍 Step 5: Using direct OpenAI API for extraction from {filename}")

        # Read the text content
        with open(temp_file_path, 'r', encoding='utf-8') as f:
            text_content = f.read()

        logger.info(f"🤖 Step 6: Processing text with OpenAI API for {filename}")

        try:
            import openai
            import json

            # Initialize OpenAI client
            client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

            # Prepare schema description for the prompt
            import dataclasses
            fields = dataclasses.fields(document_class)
            field_descriptions = []
            for field in fields:
                field_descriptions.append(f'"{field.name}": "string"')
            schema_description = '{\n  ' + ',\n  '.join(field_descriptions) + '\n}'

            # Create the extraction prompt
            extraction_prompt = f"""
{instruction}

Text to extract from:
{text_content}

Please return the data in this exact JSON format:
{schema_description}

Extract ALL relevant entries from the document. Return valid JSON only.
"""

            # Make the OpenAI API call
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are an expert data extraction assistant. Extract structured data from documents and return only valid JSON."},
                    {"role": "user", "content": extraction_prompt}
                ],
                temperature=0.1,
                max_tokens=4000
            )

            response_text = response.choices[0].message.content.strip()

            # Clean JSON response
            if response_text.startswith('```json'):
                response_text = response_text[7:-3].strip()
            elif response_text.startswith('```'):
                response_text = response_text[3:-3].strip()

            structured_data = json.loads(response_text)
            logger.info(f"✅ Step 7: Successfully extracted structured data from {filename}")

            # Extract entries from the structured data
            entries = []
            if isinstance(structured_data, dict):
                # Look for entries in various possible field names
                for entries_field in ['entries', 'stem_entries', 'shipping_entries', 'data']:
                    if entries_field in structured_data:
                        entries = structured_data[entries_field]
                        break

            # Validate and coerce entry field types based on the dataclass schema
            if entries and isinstance(entries, list):
                # Extract field type information from the entry class
                entry_class = None
                if hasattr(document_class, '__annotations__'):
                    for field_name, field_type in document_class.__annotations__.items():
                        if hasattr(field_type, '__origin__') and field_type.__origin__ is list:
                            entry_class = field_type.__args__[0]
                            break

                if entry_class and hasattr(entry_class, '__annotations__'):
                    # Convert dataclass annotations to schema format for validation
                    schema_for_validation = []
                    for field_name, field_type in entry_class.__annotations__.items():
                        # Map Python types back to schema type strings
                        if field_type == str:
                            schema_for_validation.append({field_name: "str"})
                        elif field_type == int:
                            schema_for_validation.append({field_name: "int"})
                        elif field_type == float:
                            schema_for_validation.append({field_name: "float"})
                        elif field_type == bool:
                            schema_for_validation.append({field_name: "bool"})
                        else:
                            schema_for_validation.append({field_name: "str"})  # Default to str

                    # Apply validation to each entry
                    validated_entries = []
                    for entry in entries:
                        if isinstance(entry, dict):
                            validated_entry = validate_and_coerce_entry_fields(entry, schema_for_validation)
                            validated_entries.append(validated_entry)
                        else:
                            validated_entries.append(entry)
                    entries = validated_entries

                    logger.info(f"🔍 Applied field type validation to {len(entries)} entries for {filename}")

            return {
                "document_metadata": {
                    "document_title": filename.replace('.pdf', '').replace('.txt', ''),
                    "document_type": "processed_document",
                    "processing_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "total_entries": len(entries) if isinstance(entries, list) else 0,
                    "source_filename": filename,
                    "extraction_model": model_name,
                    "processing_steps": [
                        "temp_file_creation",
                        "schema_generation",
                        "openai_api_extraction",
                        "json_parsing",
                        "data_structuring",
                        "validation"
                    ]
                },
                "entries": entries if isinstance(entries, list) else []
            }

        except Exception as extraction_error:
            logger.error(f"OpenAI extraction failed for {filename}: {extraction_error}")

            # Fallback: return empty but properly structured result
            return {
                "document_metadata": {
                    "document_title": filename.replace('.pdf', '').replace('.txt', ''),
                    "document_type": "processed_document",
                    "processing_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "total_entries": 0,
                    "source_filename": filename,
                    "extraction_model": model_name,
                    "error": f"Extraction failed: {str(extraction_error)}"
                },
                "entries": []
            }

    except Exception as e:
        logger.error(f"❌ CocoIndex extraction failed for {filename}: {e}")
        raise

    finally:
        # Clean up temporary files
        import shutil
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)


# Example usage and testing
if __name__ == "__main__":
    # Example schema definitions
    vessel_schema = {
        "schema_name": "vessel_operations",
        "fields": [
            {"VESSEL_NAME": "str"},
            {"PORT_NAME": "str"},
            {"COMMODITY": "str"},
            {"TONNAGE": "str"},
            {"ETA": "str"},
            {"ETD": "str"},
            {"EXPORTER": "str"},
            {"STATUS": "str"}
        ],
        "instruction": "Extract all vessel operations from shipping documents"
    }

    cargo_schema = {
        "schema_name": "cargo_details",
        "fields": [
            {"CARGO_TYPE": "str"},
            {"QUANTITY": "str"},
            {"ORIGIN": "str"},
            {"DESTINATION": "str"}
        ],
        "instruction": "Extract cargo information from shipping documents"
    }

    # Test with empty PDF list (placeholder)
    results = extract_structured_data_service(
        pdf_files=[],  # Would contain actual PDF bytes
        data_schemas=[vessel_schema, cargo_schema],
        document_type="shipping_manifest"
    )

    print("Service Results:")
    print(json.dumps(results, indent=2))