"""
Preprocess ALL PDFs to text files for CocoIndex
Converts all PDF files to clean text that CocoIndex can process
"""

import os
import pymupdf4llm
from pathlib import Path
import json
from datetime import datetime


def preprocess_all_pdfs():
    """Convert ALL PDFs to text files for CocoIndex processing"""

    # Automatically discover ALL PDF files in the directory
    pdf_dir = Path("pdf_documents")
    if not pdf_dir.exists():
        print(f"❌ PDF directory not found: {pdf_dir}")
        return []

    # Get ALL PDF files
    all_pdfs = list(pdf_dir.glob("*.pdf"))
    if not all_pdfs:
        print(f"❌ No PDF files found in {pdf_dir}")
        return []

    print(f"🔍 Found {len(all_pdfs)} PDF files to process:")
    for pdf_path in all_pdfs:
        print(f"   📄 {pdf_path.name}")

    # Convert to list of filenames for processing
    pdf_files_to_process = [pdf.name for pdf in all_pdfs]

    # Create directory for converted text files
    text_dir = Path("pdf_text_converted")
    text_dir.mkdir(exist_ok=True)

    print("🔄 Converting ALL PDFs to Text for CocoIndex")
    print("=" * 60)

    results = []

    for pdf_name in pdf_files_to_process:
        pdf_path = Path("pdf_documents") / pdf_name

        if not pdf_path.exists():
            print(f"❌ {pdf_name} - File not found")
            continue

        print(f"\n📄 Processing: {pdf_name}")

        try:
            # Convert with pymupdf4llm
            print("   🔄 Converting to markdown...")
            markdown_content = pymupdf4llm.to_markdown(str(pdf_path))

            if not markdown_content.strip():
                print("   ❌ Empty content after conversion")
                continue

            # Create clean filename
            clean_name = Path(pdf_name).stem.replace(' ', '_').replace('(', '').replace(')', '').replace('-', '_')
            while '__' in clean_name:
                clean_name = clean_name.replace('__', '_')
            clean_name = clean_name.lower()

            # Save as text file with metadata
            text_filename = f"{clean_name}.txt"
            text_path = text_dir / text_filename

            # Create metadata header
            metadata = {
                "original_pdf": pdf_name,
                "converted_by": "pymupdf4llm",
                "conversion_date": datetime.now().isoformat(),
                "content_length": len(markdown_content),
                "clean_name": clean_name
            }

            # Write text file with metadata header + content
            with open(text_path, 'w', encoding='utf-8') as f:
                f.write(f"# METADATA\n")
                f.write(f"# Original PDF: {pdf_name}\n")
                f.write(f"# Converted by: pymupdf4llm\n")
                f.write(f"# Conversion date: {datetime.now().isoformat()}\n")
                f.write(f"# Content length: {len(markdown_content)} characters\n")
                f.write(f"# Clean name: {clean_name}\n")
                f.write(f"\n# CONTENT\n")
                f.write(markdown_content)

            print(f"   ✅ Converted successfully")
            print(f"   📁 Saved as: {text_filename}")
            print(f"   📏 Content length: {len(markdown_content):,} characters")

            results.append({
                "original_pdf": pdf_name,
                "text_file": text_filename,
                "clean_name": clean_name,
                "content_length": len(markdown_content),
                "status": "success"
            })

        except Exception as e:
            print(f"   ❌ Conversion failed: {e}")
            results.append({
                "original_pdf": pdf_name,
                "text_file": None,
                "clean_name": clean_name if 'clean_name' in locals() else pdf_name,
                "content_length": 0,
                "status": "error",
                "error": str(e)
            })

    # Save conversion summary
    summary_path = text_dir / "conversion_summary.json"
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump({
            "conversion_date": datetime.now().isoformat(),
            "total_pdfs": len(pdf_files_to_process),
            "successful_conversions": len([r for r in results if r["status"] == "success"]),
            "failed_conversions": len([r for r in results if r["status"] == "error"]),
            "results": results
        }, f, indent=2)

    # Final summary
    successful = [r for r in results if r["status"] == "success"]
    failed = [r for r in results if r["status"] == "error"]

    print(f"\n{'='*60}")
    print("📊 CONVERSION SUMMARY")
    print(f"{'='*60}")
    print(f"✅ Successful: {len(successful)}/{len(pdf_files_to_process)}")
    print(f"❌ Failed: {len(failed)}/{len(pdf_files_to_process)}")

    if successful:
        print("\n📂 Text files ready for CocoIndex:")
        for result in successful:
            print(f"   • {result['text_file']} ({result['content_length']:,} chars)")

    if failed:
        print("\n❌ Failed conversions:")
        for result in failed:
            print(f"   • {result['original_pdf']}: {result.get('error', 'Unknown error')}")

    print(f"\n💾 Summary saved: {summary_path}")
    print(f"📁 Text files in: {text_dir}")

    return results


if __name__ == "__main__":
    results = preprocess_all_pdfs()