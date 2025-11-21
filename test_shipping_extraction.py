#!/usr/bin/env python3
"""
Test Shipping Extraction with Proven BAML Functions

This script uses the hardcoded BAML shipping extraction functions
that we know work correctly for shipping manifest data.
"""

import sys
import json
import time
from pathlib import Path
from typing import Dict, Any

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from src.steps.pdf_to_markdown import pdf_to_markdown_step
from src.steps.orientation_detection import detect_orientation_step
from src.steps.baml_extraction import baml_extraction_step


def test_shipping_extraction_on_pdf(pdf_path: Path, output_dir: Path) -> Dict[str, Any]:
    """Test shipping extraction on a specific PDF using proven functions."""
    print(f"\n🔍 Testing shipping extraction on {pdf_path.name}")

    start_time = time.time()

    try:
        # Step 1: Convert PDF to markdown
        print("  📄 Converting PDF to markdown...")
        markdown_content = pdf_to_markdown_step(str(pdf_path))

        # Step 2: Detect table orientation
        print("  🧭 Detecting table orientation...")
        orientation_result = detect_orientation_step(
            document_text=markdown_content,
            filename=pdf_path.name
        )

        # Step 3: Extract shipping data
        print(f"  🚢 Extracting shipping data (orientation: {orientation_result['orientation']})...")
        shipping_result = extract_shipping_data_step(
            document_text=markdown_content,
            document_title=pdf_path.stem,
            table_orientation=orientation_result['orientation']
        )

        processing_time = time.time() - start_time

        # Combine results
        result = {
            "metadata": {
                "source_file": str(pdf_path),
                "document_title": pdf_path.stem,
                "processing_time": processing_time,
                "table_orientation": orientation_result
            },
            "shipping_data": shipping_result
        }

        # Step 4: Save results
        output_file = output_dir / f"{pdf_path.stem}_shipping_extraction.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=str)

        total_entries = len(shipping_result.get('stem_entries', []))
        print(f"  ✅ Extracted {total_entries} shipping entries in {processing_time:.1f}s")
        print(f"  📁 Saved to: {output_file}")

        return result

    except Exception as e:
        print(f"  ❌ Failed: {e}")
        return {
            "error": str(e),
            "processing_time": time.time() - start_time,
            "metadata": {"source_file": str(pdf_path)}
        }


def display_shipping_preview(result: Dict[str, Any], max_records: int = 3):
    """Display a preview of extracted shipping data."""
    if "error" in result:
        print(f"    Error: {result['error']}")
        return

    shipping_data = result.get("shipping_data", {})
    entries = shipping_data.get("stem_entries", [])

    if not entries:
        print("    No shipping entries extracted")
        return

    print(f"    📊 Preview of extracted shipping data ({len(entries)} total entries):")
    print(f"    Document: {shipping_data.get('document_title', 'Unknown')}")
    print(f"    Port Authority: {shipping_data.get('port_authority', 'Unknown')}")
    print(f"    Period: {shipping_data.get('stem_period', 'Unknown')}")

    # Show sample entries
    for i, entry in enumerate(entries[:max_records]):
        print(f"    Entry {i+1}:")
        print(f"      Vessel: {entry.get('vessel_name', 'N/A')}")
        print(f"      Port: {entry.get('port_name', 'N/A')}")
        print(f"      Commodity: {entry.get('commodity', 'N/A')}")
        print(f"      Tonnage: {entry.get('tonnage', 'N/A')}")
        print(f"      ETA: {entry.get('eta', 'N/A')}")
        print(f"      Exporter: {entry.get('exporter', 'N/A')}")
        print(f"      Status: {entry.get('status', 'N/A')}")


def main():
    """Main test function."""
    import argparse

    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Test shipping extraction with proven BAML functions')
    parser.add_argument('--all-pdfs', action='store_true',
                       help='Process all PDFs (default: only first PDF)')
    parser.add_argument('--max-pdfs', type=int,
                       help='Maximum number of PDFs to process')

    args = parser.parse_args()

    # Load environment variables
    load_dotenv()

    print("🚢 Testing Shipping Extraction with Proven BAML Functions")
    print("=" * 65)

    # Setup directories
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    test_output_dir = Path(f"outputs/test_runs/{timestamp}_shipping_extraction")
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

    # Determine which PDFs to process
    if args.all_pdfs:
        pdfs_to_process = original_pdfs
        print(f"\n🎯 Processing ALL {len(pdfs_to_process)} PDFs")
    else:
        pdfs_to_process = original_pdfs[:1]
        print(f"\n🎯 Testing shipping extraction on first PDF: {pdfs_to_process[0].name}")

    all_results = []
    total_start_time = time.time()

    # Process each PDF
    for pdf_idx, pdf_path in enumerate(pdfs_to_process):
        print(f"\n{'=' * 80}")
        print(f"📄 Processing PDF {pdf_idx + 1}/{len(pdfs_to_process)}: {pdf_path.name}")
        print(f"{'=' * 80}")

        result = test_shipping_extraction_on_pdf(pdf_path, test_output_dir)
        result['pdf_name'] = pdf_path.name
        all_results.append(result)

        # Show preview of results
        display_shipping_preview(result)

    total_time = time.time() - total_start_time

    # Create overall summary
    print(f"\n" + "=" * 65)
    print("📋 SHIPPING EXTRACTION SUMMARY")
    print("=" * 65)

    successful_results = [r for r in all_results if "error" not in r]
    failed_results = [r for r in all_results if "error" in r]

    print(f"📊 Overall Statistics:")
    print(f"Documents processed: {len(pdfs_to_process)}")
    print(f"Successful extractions: {len(successful_results)}/{len(all_results)}")
    print(f"Total processing time: {total_time:.1f}s")

    if successful_results:
        # Calculate aggregate stats
        total_entries = sum(
            len(r.get('shipping_data', {}).get('stem_entries', []))
            for r in successful_results
        )
        print(f"Total shipping entries extracted: {total_entries}")

        # Group results by PDF
        print(f"\n📄 Results by PDF:")
        for result in successful_results:
            pdf_name = result.get('pdf_name', 'unknown')
            entries_count = len(result.get('shipping_data', {}).get('stem_entries', []))
            processing_time = result.get('metadata', {}).get('processing_time', 0)
            orientation = result.get('metadata', {}).get('table_orientation', {}).get('orientation', 'Unknown')

            print(f"  📄 {pdf_name}:")
            print(f"    ✅ Entries extracted: {entries_count}")
            print(f"    ⏱️  Processing time: {processing_time:.1f}s")
            print(f"    🧭 Table orientation: {orientation}")

        # Save comprehensive summary
        summary_data = {
            "test_summary": {
                "total_pdfs": len(pdfs_to_process),
                "successful_extractions": len(successful_results),
                "failed_extractions": len(failed_results),
                "total_processing_time": total_time,
                "total_shipping_entries": total_entries
            },
            "detailed_results": all_results
        }

        summary_file = test_output_dir / f"shipping_extraction_summary_{int(time.time())}.json"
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
    print("\n🎉 Shipping extraction testing completed!")
    print("\nUsage examples:")
    print("• Run on all PDFs: python test_shipping_extraction.py --all-pdfs")
    print("• Limit PDFs: python test_shipping_extraction.py --all-pdfs --max-pdfs 3")


if __name__ == "__main__":
    main()