#!/usr/bin/env python3
"""
Test Dynamic Extraction with User-Specified Schemas

This script demonstrates how users can specify custom column schemas
and extract data dynamically from PDFs using the new BAML dynamic extraction pipeline.
"""

import sys
import json
import time
from pathlib import Path
from typing import Dict, Any

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from src.models.user_schema import UserSchema, ColumnSpec, ColumnType, SHIPPING_STEM_SCHEMA
from src.steps.pdf_to_markdown import pdf_to_markdown_step
from src.steps.dynamic_extraction import extract_with_user_schema, create_extraction_summary


def create_custom_shipping_schema() -> UserSchema:
    """Create a custom shipping schema with fewer columns."""
    return UserSchema(
        schema_name="simple_shipping",
        description="Extract basic shipping information with custom columns",
        columns=[
            ColumnSpec("vessel", ColumnType.STRING, "Ship or vessel name"),
            ColumnSpec("port", ColumnType.STRING, "Port of operation"),
            ColumnSpec("cargo", ColumnType.STRING, "Type of cargo or commodity"),
            ColumnSpec("quantity", ColumnType.NUMBER, "Cargo quantity or tonnage"),
            ColumnSpec("arrival_date", ColumnType.DATE, "Expected arrival date"),
            ColumnSpec("shipper", ColumnType.STRING, "Shipping company or exporter")
        ],
        extraction_instructions="Focus on essential shipping data only. Skip administrative fields."
    )


def create_financial_schema() -> UserSchema:
    """Create a schema for financial data extraction."""
    return UserSchema(
        schema_name="financial_data",
        description="Extract financial transaction information",
        columns=[
            ColumnSpec("transaction_date", ColumnType.DATE, "Date of transaction"),
            ColumnSpec("amount", ColumnType.CURRENCY, "Transaction amount"),
            ColumnSpec("description", ColumnType.TEXT, "Transaction description"),
            ColumnSpec("reference_number", ColumnType.STRING, "Reference or invoice number"),
            ColumnSpec("company", ColumnType.STRING, "Company or entity name")
        ]
    )


def test_schema_on_pdf(pdf_path: Path, user_schema: UserSchema, output_dir: Path) -> Dict[str, Any]:
    """Test a user schema on a specific PDF."""
    print(f"\n🔍 Testing schema '{user_schema.schema_name}' on {pdf_path.name}")

    start_time = time.time()

    try:
        # Step 1: Convert PDF to markdown
        print("  📄 Converting PDF to markdown...")
        markdown_content = pdf_to_markdown_step(str(pdf_path))

        # Step 2: Extract with user schema
        print(f"  🤖 Extracting data with {len(user_schema.columns)} columns...")
        result = extract_with_user_schema(
            document_text=markdown_content,
            user_schema=user_schema,
            document_title=pdf_path.stem,
            source_file=str(pdf_path)
        )

        processing_time = time.time() - start_time

        # Step 3: Save results
        output_file = output_dir / f"{pdf_path.stem}_{user_schema.schema_name}_dynamic.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        print(f"  ✅ Extracted {result['summary']['total_records']} records in {processing_time:.1f}s")
        print(f"  📁 Saved to: {output_file}")

        # Add timing to result
        result['processing_time'] = processing_time
        return result

    except Exception as e:
        print(f"  ❌ Failed: {e}")
        return {"error": str(e), "processing_time": time.time() - start_time}


def display_extraction_preview(result: Dict[str, Any], max_records: int = 3):
    """Display a preview of extracted data."""
    if "error" in result:
        print(f"    Error: {result['error']}")
        return

    data = result.get("data", [])
    if not data:
        print("    No data extracted")
        return

    print(f"    📊 Preview of extracted data ({len(data)} total records):")

    # Show column headers
    if data:
        columns = list(data[0].keys())
        print(f"    Columns: {', '.join(columns)}")

        # Show sample records
        for i, record in enumerate(data[:max_records]):
            print(f"    Record {i+1}:")
            for col, value in record.items():
                display_value = value[:50] + "..." if len(str(value)) > 50 else value
                print(f"      {col}: {display_value}")


def main():
    """Main test function."""
    import argparse

    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Test dynamic extraction with user schemas')
    parser.add_argument('--all-pdfs', action='store_true',
                       help='Process all PDFs (default: only first PDF)')
    parser.add_argument('--schema', choices=['shipping', 'custom', 'financial', 'all'],
                       default='shipping', help='Which schema to test (default: shipping)')
    parser.add_argument('--max-pdfs', type=int,
                       help='Maximum number of PDFs to process')

    args = parser.parse_args()

    # Load environment variables
    load_dotenv()

    print("🚀 Testing Dynamic Data Extraction with User Schemas")
    print("=" * 60)

    # Setup directories
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    test_output_dir = Path(f"outputs/test_runs/{timestamp}_dynamic_extraction")
    test_output_dir.mkdir(parents=True, exist_ok=True)

    # Find test PDFs
    inputs_dir = Path("inputs")
    if not inputs_dir.exists():
        print("❌ No inputs directory found. Please add some PDF files to test.")
        return

    pdf_files = list(inputs_dir.glob("*.pdf"))
    if not pdf_files:
        print("❌ No PDF files found in inputs directory.")
        return

    # Filter out sanitized PDFs for testing
    original_pdfs = [pdf for pdf in pdf_files if not pdf.name.endswith("_sanitized.pdf")]

    if not original_pdfs:
        print("❌ No original PDF files found (only sanitized versions).")
        return

    # Apply limits
    if args.max_pdfs:
        original_pdfs = original_pdfs[:args.max_pdfs]

    print(f"📁 Found {len(original_pdfs)} PDF files to test")

    # Define test schemas
    schema_options = {
        'shipping': SHIPPING_STEM_SCHEMA,
        'custom': create_custom_shipping_schema(),
        'financial': create_financial_schema()
    }

    if args.schema == 'all':
        test_schemas = list(schema_options.values())
    else:
        test_schemas = [schema_options[args.schema]]

    # Determine which PDFs to process
    if args.all_pdfs:
        pdfs_to_process = original_pdfs
        print(f"\n🎯 Processing ALL {len(pdfs_to_process)} PDFs with {len(test_schemas)} schema(s)")
    else:
        pdfs_to_process = original_pdfs[:1]
        print(f"\n🎯 Testing schema(s) on first PDF: {pdfs_to_process[0].name}")

    all_results = []
    total_start_time = time.time()

    # Process each PDF with each schema
    for pdf_idx, pdf_path in enumerate(pdfs_to_process):
        print(f"\n{'=' * 80}")
        print(f"📄 Processing PDF {pdf_idx + 1}/{len(pdfs_to_process)}: {pdf_path.name}")
        print(f"{'=' * 80}")

        for schema_idx, schema in enumerate(test_schemas):
            print(f"\n" + "─" * 50)
            print(f"Schema {schema_idx + 1}/{len(test_schemas)}: {schema.schema_name}")
            print(f"Description: {schema.description}")
            print(f"Columns ({len(schema.columns)}):")
            for col in schema.columns:
                print(f"  • {col.name} ({col.type.value})" +
                      (f" - {col.description}" if col.description else ""))

            result = test_schema_on_pdf(pdf_path, schema, test_output_dir)
            result['pdf_name'] = pdf_path.name  # Add PDF name to result
            all_results.append(result)

            # Show preview of results
            display_extraction_preview(result)

    total_time = time.time() - total_start_time

    # Create overall summary
    print(f"\n" + "=" * 60)
    print("📋 EXTRACTION SUMMARY")
    print("=" * 60)

    successful_results = [r for r in all_results if "error" not in r]
    failed_results = [r for r in all_results if "error" in r]

    print(f"📊 Overall Statistics:")
    print(f"Documents processed: {len(pdfs_to_process)}")
    print(f"Schemas tested: {len(test_schemas)}")
    print(f"Total extractions attempted: {len(all_results)}")
    print(f"Successful extractions: {len(successful_results)}/{len(all_results)}")
    print(f"Total processing time: {total_time:.1f}s")

    if successful_results:
        # Calculate aggregate stats
        total_records = sum(r['summary']['total_records'] for r in successful_results)
        successful_records = sum(r['summary']['successful_extractions'] for r in successful_results)

        print(f"Total records extracted: {total_records}")
        print(f"Successful records: {successful_records}")

        # Group results by PDF
        results_by_pdf = {}
        for result in all_results:
            pdf_name = result.get('pdf_name', 'unknown')
            if pdf_name not in results_by_pdf:
                results_by_pdf[pdf_name] = []
            results_by_pdf[pdf_name].append(result)

        print(f"\n📄 Results by PDF:")
        for pdf_name, pdf_results in results_by_pdf.items():
            pdf_successful = [r for r in pdf_results if "error" not in r]
            pdf_failed = [r for r in pdf_results if "error" in r]
            print(f"  📄 {pdf_name}:")
            print(f"    ✅ Successful: {len(pdf_successful)}/{len(pdf_results)} schemas")

            for result in pdf_successful:
                schema_name = result['metadata']['schema_name']
                records = result['summary']['total_records']
                print(f"      • {schema_name}: {records} records")

            if pdf_failed:
                print(f"    ❌ Failed schemas: {len(pdf_failed)}")

        # Save comprehensive summary
        summary_data = {
            "test_summary": {
                "total_pdfs": len(pdfs_to_process),
                "total_schemas": len(test_schemas),
                "successful_extractions": len(successful_results),
                "failed_extractions": len(failed_results),
                "total_processing_time": total_time,
                "average_time_per_extraction": total_time / len(all_results) if all_results else 0
            },
            "pdf_results": results_by_pdf,
            "detailed_results": all_results
        }

        summary_file = test_output_dir / f"dynamic_extraction_summary_{int(time.time())}.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary_data, f, indent=2, ensure_ascii=False, default=str)

        print(f"\n📁 Comprehensive summary saved to: {summary_file}")

    if failed_results:
        print(f"\n❌ Failed Extractions ({len(failed_results)}):")
        for result in failed_results:
            pdf_name = result.get('pdf_name', 'unknown')
            error = result.get('error', 'Unknown error')
            print(f"  • {pdf_name}: {error}")

    print(f"\n📁 All results saved in: {test_output_dir}")

    print("\n🎉 Dynamic extraction testing completed!")
    print("\nUsage examples:")
    print("• Run on all PDFs: python test_dynamic_extraction.py --all-pdfs")
    print("• Test specific schema: python test_dynamic_extraction.py --schema custom")
    print("• Limit PDFs: python test_dynamic_extraction.py --all-pdfs --max-pdfs 3")
    print("• Test all schemas on all PDFs: python test_dynamic_extraction.py --all-pdfs --schema all")
    print("\nNext steps:")
    print("• Review the JSON output files to see extracted data")
    print("• Create your own custom schemas using the UserSchema class")
    print("• Integrate dynamic extraction into your processing pipeline")


if __name__ == "__main__":
    main()