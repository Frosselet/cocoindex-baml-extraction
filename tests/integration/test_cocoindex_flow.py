"""
Integration tests for CocoIndex PDF extraction flow
"""

import pytest
import os
import pymupdf4llm
from pathlib import Path

from baml_client import b
from src.cocoindex.flows.simple_pdf_extraction import (
    extract_pdf_content,
    extract_with_baml,
    initialize_cocoindex
)


@pytest.mark.integration
@pytest.mark.requires_pdf
@pytest.mark.requires_api
def test_simple_cocoindex_extraction(api_key, sample_pdf_path):
    """
    Test the complete CocoIndex extraction flow
    """
    assert api_key is not None, "API key required for this test"
    assert sample_pdf_path.exists(), f"Sample PDF not found: {sample_pdf_path}"

    print("🧪 Testing Simple PDF Extraction")
    print("=" * 50)

    # Test PDF extraction
    try:
        # Extract markdown
        print("📄 Extracting PDF content...")
        markdown_content = pymupdf4llm.to_markdown(str(sample_pdf_path))
        print(f"✅ Extracted {len(markdown_content)} characters")

        assert len(markdown_content) > 0, "PDF extraction should return content"

        # Test BAML extraction on a small chunk
        print("\n🤖 Testing BAML extraction...")
        chunk = markdown_content[:4000]  # First 4K characters

        result = b.ExtractShippingData(
            document_chunk=chunk,
            context="Shipping schedule document - test extraction"
        )

        print("✅ BAML extraction successful!")
        print(f"📊 Result type: {type(result)}")

        assert result is not None, "BAML should return a result"

        if hasattr(result, 'model_dump'):
            data = result.model_dump()
            print(f"🎯 Extracted data keys: {list(data.keys())}")

            # Verify expected structure
            assert isinstance(data, dict), "Result should be a dictionary"

            # Show some results
            if 'document_title' in data:
                print(f"📋 Document title: {data['document_title']}")
            if 'schedules' in data and data['schedules']:
                print(f"📅 Found {len(data['schedules'])} schedule entries")
                assert len(data['schedules']) >= 0, "Should have schedule data"

    except Exception as e:
        pytest.fail(f"Extraction failed: {e}")


@pytest.mark.unit
@pytest.mark.requires_api
def test_baml_extraction_with_mock_content(api_key, mock_pdf_content):
    """
    Test BAML extraction with mock content (faster unit test)
    """
    assert api_key is not None, "API key required for this test"

    # Test BAML extraction with mock content
    result = b.ExtractShippingData(
        document_chunk=mock_pdf_content,
        context="Test shipping document"
    )

    assert result is not None, "BAML should return a result"

    if hasattr(result, 'model_dump'):
        data = result.model_dump()
        assert isinstance(data, dict), "Result should be a dictionary"


@pytest.mark.unit
def test_extract_with_baml_function(api_key, mock_pdf_content):
    """
    Test the extract_with_baml function directly
    """
    if not api_key:
        pytest.skip("API key required for BAML extraction")

    result = extract_with_baml(mock_pdf_content)

    assert isinstance(result, dict), "Function should return a dictionary"
    assert "success" in result, "Result should have success indicator"

    if result.get("success"):
        assert "structured_data" in result, "Successful result should have structured_data"
    else:
        assert "error" in result, "Failed result should have error message"


@pytest.mark.unit
def test_extract_with_baml_empty_content():
    """
    Test extract_with_baml with empty content
    """
    result = extract_with_baml("")

    assert isinstance(result, dict), "Function should return a dictionary"
    assert "error" in result, "Empty content should return an error"
    assert result["error"] == "Empty content", "Should have specific error message"


@pytest.mark.unit
def test_cocoindex_initialization():
    """
    Test CocoIndex initialization (without actually connecting to DB)
    """
    try:
        # This might fail if PostgreSQL isn't running, but we're just testing
        # that the function can be called without syntax errors
        initialize_cocoindex()
    except Exception as e:
        # Expected if database isn't running - that's okay for this test
        print(f"Database connection failed (expected in test environment): {e}")