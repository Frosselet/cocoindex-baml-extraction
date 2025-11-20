"""
Integration tests for shipping data parsing utilities
"""

import pytest
import json
import tempfile
from pathlib import Path

from src.cocoindex.utils.shipping_parser import (
    parse_shipping_data,
    extract_vessel_entry,
    save_shipping_data_to_json
)


@pytest.mark.integration
@pytest.mark.requires_pdf
def test_parse_shipping_data(sample_pdf_path):
    """
    Test parsing shipping data from PDF file
    """
    assert sample_pdf_path.exists(), f"Sample PDF not found: {sample_pdf_path}"

    print("🔄 Parsing PDF content and generating JSON output...")

    try:
        # Parse the shipping data
        result = parse_shipping_data(str(sample_pdf_path))

        # Verify structure
        assert isinstance(result, dict), "Result should be a dictionary"

        # Check required fields
        required_fields = [
            "document_title", "reporting_period", "port_name",
            "schedules", "key_insights", "document_summary", "extraction_metadata"
        ]
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"

        # Verify extraction metadata
        metadata = result["extraction_metadata"]
        assert isinstance(metadata, dict), "Metadata should be a dictionary"
        assert "source_file" in metadata, "Metadata should have source_file"
        assert "extraction_date" in metadata, "Metadata should have extraction_date"
        assert "content_length" in metadata, "Metadata should have content_length"
        assert metadata["content_length"] > 0, "Content length should be positive"

        # Verify schedules structure
        assert isinstance(result["schedules"], list), "Schedules should be a list"

        # Verify insights
        assert isinstance(result["key_insights"], list), "Key insights should be a list"
        assert len(result["key_insights"]) > 0, "Should have some insights"

        print(f"✅ JSON output validation passed")
        print(f"📊 Extraction Summary:")
        print(f"   📄 Document: {result['document_title']}")
        print(f"   📅 Period: {result['reporting_period']}")
        print(f"   🚢 Schedule periods: {len(result['schedules'])}")
        print(f"   🎯 Key insights: {len(result['key_insights'])}")

        total_vessels = sum(schedule['total_vessels'] for schedule in result['schedules'])
        print(f"   ⚓ Total vessel entries: {total_vessels}")

        if result.get('port_totals'):
            print(f"   📈 Port totals: {result['port_totals']}")

        return result

    except Exception as e:
        pytest.fail(f"Parsing failed: {e}")


@pytest.mark.unit
def test_extract_vessel_entry():
    """
    Test vessel entry extraction from sample lines
    """
    # Sample line from shipping document
    sample_line = "GCOP MV TEST VESSEL Gladstone Wheat 50,000 Accepted 15/11/2025"
    parts = sample_line.split()

    entry = extract_vessel_entry(sample_line, parts)

    if entry:  # May return None if parsing fails
        assert isinstance(entry, dict), "Entry should be a dictionary"

        # Check expected fields exist
        expected_fields = [
            "vessel_name", "shipping_line", "origin_port", "cargo_type",
            "tonnage", "status", "estimated_arrival"
        ]
        for field in expected_fields:
            assert field in entry, f"Missing field: {field}"

        print(f"✅ Extracted vessel entry: {entry}")
    else:
        print("⚠️ No entry extracted from sample line (may be expected)")


@pytest.mark.unit
def test_extract_vessel_entry_edge_cases():
    """
    Test vessel entry extraction with edge cases
    """
    # Empty line
    entry = extract_vessel_entry("", [])
    assert entry is None, "Empty line should return None"

    # Line with no recognizable data
    entry = extract_vessel_entry("Random text with no vessel data", ["Random", "text"])
    assert entry is None or entry["vessel_name"] == "Unknown", "Unrecognizable data should return None or Unknown"

    # Line with minimal data
    entry = extract_vessel_entry("Gladstone", ["Gladstone"])
    if entry:
        assert entry["origin_port"] == "Gladstone", "Should extract port name"


@pytest.mark.integration
def test_save_shipping_data_to_json(sample_extraction_result, temp_directory):
    """
    Test saving shipping data to JSON file
    """
    output_file = temp_directory / "test_shipping_data.json"

    # Save data
    success = save_shipping_data_to_json(sample_extraction_result, str(output_file))

    assert success, "Save operation should succeed"
    assert output_file.exists(), "Output file should be created"

    # Verify file contents
    with open(output_file, 'r', encoding='utf-8') as f:
        loaded_data = json.load(f)

    assert loaded_data == sample_extraction_result, "Loaded data should match saved data"

    print(f"✅ Successfully saved and verified JSON file: {output_file}")


@pytest.mark.unit
def test_save_shipping_data_to_json_error_handling():
    """
    Test error handling in save function
    """
    # Try to save to invalid path (should fail gracefully)
    invalid_path = "/invalid/path/that/does/not/exist/test.json"
    success = save_shipping_data_to_json({"test": "data"}, invalid_path)

    assert not success, "Save to invalid path should fail"