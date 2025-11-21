#!/usr/bin/env python3
"""
Test the document extraction service with simulated PDF content
"""

import json
from document_extraction_service import extract_structured_data_service, ExtractionConfig

def test_service():
    """Test the extraction service with simulated PDF data"""

    # Simulate PDF file content as bytes
    pdf_content_1 = b"PDF content for shipping document 1 - contains vessel operations"
    pdf_content_2 = b"PDF content for shipping document 2 - contains more vessel data"

    # Define data schemas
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
        "instruction": "Extract all vessel operations from shipping documents including vessel names, ports, commodities, tonnage, ETA/ETD times, exporters and loading status."
    }

    cargo_schema = {
        "schema_name": "cargo_details",
        "fields": [
            {"CARGO_TYPE": "str"},
            {"QUANTITY": "str"},
            {"ORIGIN": "str"},
            {"DESTINATION": "str"},
            {"LOADING_DATE": "str"}
        ],
        "instruction": "Extract cargo information including type, quantity, origin, destination and loading dates."
    }

    port_operations_schema = {
        "schema_name": "port_operations",
        "fields": [
            {"PORT_NAME": "str"},
            {"BERTH_NUMBER": "str"},
            {"OPERATION_TYPE": "str"},
            {"SCHEDULED_TIME": "str"},
            {"STATUS": "str"}
        ],
        "instruction": "Extract port operations including port names, berth assignments, operation types, schedules and status."
    }

    # Configure extraction with retry policies
    extraction_config = ExtractionConfig(
        models=[
            {"name": "gpt-4o", "retries": 2, "timeout": 60},
            {"name": "gpt-3.5-turbo", "retries": 2, "timeout": 45},
            {"name": "claude-3-sonnet", "retries": 1, "timeout": 30}
        ]
    )

    # Test the service
    print("🚀 Testing Document Extraction Service")
    print("=" * 50)

    results = extract_structured_data_service(
        pdf_files=[pdf_content_1, pdf_content_2],
        data_schemas=[vessel_schema, cargo_schema, port_operations_schema],
        document_type="shipping_manifest",
        extraction_config=extraction_config
    )

    print("\n📊 Extraction Results:")
    print("=" * 50)
    print(json.dumps(results, indent=2))

    # Analyze results
    print("\n🔍 Results Analysis:")
    print("=" * 50)

    for schema_name, schema_results in results.items():
        print(f"\n📋 Schema: {schema_name}")
        print(f"   Documents Processed: {schema_results['documents_processed']}")
        print(f"   Results Count: {len(schema_results['extraction_results'])}")

        for i, doc_result in enumerate(schema_results['extraction_results']):
            metadata = doc_result['document_metadata']
            print(f"   Document {i+1}: {metadata['source_filename']} - Model: {metadata['extraction_model']}")

    print("\n✅ Service test completed successfully!")


if __name__ == "__main__":
    test_service()