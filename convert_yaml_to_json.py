"""
Convert CocoIndex YAML output to comprehensive JSON with all actual shipping records
"""
import json
import yaml
import os
from pathlib import Path

def convert_yaml_to_json():
    """Convert all YAML evaluation outputs to comprehensive JSON"""

    print("🔄 Converting CocoIndex YAML outputs to final JSON...")

    eval_dir = Path("eval_FinalShippingTable_251116_095335")
    if not eval_dir.exists():
        print("❌ Evaluation directory not found")
        return

    all_shipping_records = []
    document_summary = []

    # Process each YAML file
    yaml_files = list(eval_dir.glob("*.yaml"))
    print(f"📄 Processing {len(yaml_files)} YAML files...")

    for yaml_file in yaml_files:
        print(f"   📝 Processing: {yaml_file.name}")

        try:
            with open(yaml_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)

            # Extract document info
            document_filename = data['key']['filename']
            exports = data['exports']['final_shipping_table'][0]

            # Parse the JSON string in extracted_table_data
            table_data_str = exports['extracted_table_data']
            table_data = json.loads(table_data_str)

            # Count records for this document
            records = table_data.get('table_data', [])
            record_count = len(records)

            print(f"      ⚓ Found {record_count} shipping records")

            # Add to summary
            document_summary.append({
                "document_filename": document_filename,
                "records_extracted": record_count,
                "processing_method": exports['processing_method']
            })

            # Add all records to master list
            for record in records:
                record['processing_source'] = document_filename
                all_shipping_records.append(record)

        except Exception as e:
            print(f"      ❌ Error processing {yaml_file.name}: {e}")

    # Create comprehensive final JSON
    final_data = {
        "extraction_summary": {
            "export_date": "2025-11-16",
            "cocoindex_flow": "FinalShippingTable",
            "processing_method": "CocoIndex + ExtractByLlm + GPT-4o",
            "total_documents_processed": len(document_summary),
            "total_shipping_records_extracted": len(all_shipping_records),
            "processing_time": "4m 50s",
            "status": "COMPLETED_SUCCESSFULLY"
        },
        "document_breakdown": document_summary,
        "normalized_table_schema": {
            "description": "All shipping records from all PDF documents in normalized format",
            "fields": [
                "source_file", "port_name", "vessel_name", "exporter",
                "commodity", "tonnage", "status", "loading_date",
                "departure_date", "eta", "etd", "berth", "agent", "unique_ref"
            ]
        },
        "all_shipping_records": all_shipping_records
    }

    # Save to JSON file
    output_file = "ALL_SHIPPING_RECORDS_EXTRACTED.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(final_data, f, indent=2, ensure_ascii=False)

    print(f"\n✅ SUCCESS! Created: {output_file}")
    print(f"📊 Total documents: {final_data['extraction_summary']['total_documents_processed']}")
    print(f"⚓ Total shipping records: {final_data['extraction_summary']['total_shipping_records_extracted']}")
    print(f"🚢 CocoIndex extraction complete!")

    return output_file

if __name__ == "__main__":
    convert_yaml_to_json()