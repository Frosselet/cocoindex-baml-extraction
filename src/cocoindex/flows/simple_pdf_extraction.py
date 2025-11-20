"""
Simple CocoIndex + BAML PDF Extraction Flow

A working CocoIndex flow that follows the correct API patterns for PDF extraction.
"""

import os
import cocoindex as ci
from cocoindex.functions import *
from cocoindex.sources._engine_builtin_specs import LocalFile, Postgres
import pymupdf4llm

# Import generated BAML client
from baml_client import b


@ci.flow_def(name="SimplePdfExtraction")
def simple_pdf_extraction_flow(builder: ci.FlowBuilder, scope: ci.DataScope):
    """
    Simplified flow for PDF extraction that actually works
    """

    # Data source: PDF files
    pdf_files = builder.add_source(LocalFile(path="pdf_documents", included_patterns=["*.pdf"]))

    # Create a collector for the extracted data
    extracted_data = scope.add_collector(name="pdf_extractions")

    # Process each PDF file
    with pdf_files.row() as pdf:
        # Extract PDF content as markdown
        pdf["markdown_content"] = pdf["content"].transform(extract_pdf_content)

        # Extract structured data using BAML
        pdf["structured_data"] = pdf["markdown_content"].transform(extract_with_baml)

        # Collect the results
        extracted_data.collect(
            filename=pdf["file_path"],
            markdown_content=pdf["markdown_content"],
            structured_data=pdf["structured_data"]
        )

    # Export to PostgreSQL
    extracted_data.export(
        target_name="pdf_extractions",
        target_spec=Postgres(),
        primary_key_fields=["filename"]
    )


@ci.function
def extract_pdf_content(content_bytes: bytes) -> str:
    """
    Extract PDF content as markdown using pymupdf4llm
    """
    try:
        # Write bytes to a temporary file
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            tmp_file.write(content_bytes)
            tmp_file_path = tmp_file.name

        # Extract as markdown
        markdown_content = pymupdf4llm.to_markdown(tmp_file_path)

        # Clean up
        os.unlink(tmp_file_path)

        return markdown_content

    except Exception as e:
        print(f"Error extracting PDF content: {e}")
        return f"Error: {str(e)}"


@ci.function
def extract_with_baml(markdown_content: str) -> dict:
    """
    Extract structured data using BAML
    """
    try:
        if not markdown_content.strip():
            return {"error": "Empty content"}

        # Use BAML to extract structured data
        result = b.ExtractShippingData(
            document_chunk=markdown_content[:8000],  # Limit to 8K chars for API limits
            context="Shipping schedule document"
        )

        # Convert to dict
        if hasattr(result, 'model_dump'):
            return {"structured_data": result.model_dump(), "success": True}
        else:
            return {"structured_data": str(result), "success": True}

    except Exception as e:
        print(f"BAML extraction error: {e}")
        return {"error": str(e), "success": False}


def initialize_cocoindex():
    """
    Initialize CocoIndex with database configuration
    """
    database_config = ci.DatabaseConnectionSpec(
        url="postgresql://cocoindex:cocoindex@localhost:5432/cocoindex"
    )
    settings = ci.Settings(database=database_config)
    ci.init(settings)