"""
Diagnose PDF parsing issues - check what we can extract with different methods
"""
import pymupdf4llm
import PyPDF2
import io
from pathlib import Path
import traceback


def check_pdf_metadata(pdf_path):
    """Check PDF metadata to identify creator"""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            if reader.metadata:
                creator = reader.metadata.get('/Creator', 'Unknown')
                producer = reader.metadata.get('/Producer', 'Unknown')
                return creator, producer
    except Exception as e:
        return f"Error: {e}", "Error"
    return "Unknown", "Unknown"


def test_pymupdf4llm(pdf_path):
    """Test pymupdf4llm extraction"""
    try:
        content = pymupdf4llm.to_markdown(str(pdf_path))
        return True, len(content), content[:200] + "..." if len(content) > 200 else content
    except Exception as e:
        return False, 0, f"Error: {str(e)}"


def test_pypdf2(pdf_path):
    """Test PyPDF2 extraction"""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            content = ""
            for page in reader.pages:
                content += page.extract_text()
        return True, len(content), content[:200] + "..." if len(content) > 200 else content
    except Exception as e:
        return False, 0, f"Error: {str(e)}"


def diagnose_all_pdfs():
    """Diagnose all PDFs in pdf_documents directory"""
    pdf_dir = Path("pdf_documents")

    print("🔍 PDF PARSING DIAGNOSIS")
    print("=" * 80)

    results = []

    for pdf_path in pdf_dir.glob("*.pdf"):
        print(f"\n📄 {pdf_path.name}")
        print("-" * 50)

        # Check metadata
        creator, producer = check_pdf_metadata(pdf_path)
        print(f"Creator: {creator}")
        print(f"Producer: {producer}")

        # Check if likely Microsoft-generated
        is_microsoft = any(x in creator.lower() for x in ['microsoft', 'word', 'excel', 'powerpoint']) or \
                      any(x in producer.lower() for x in ['microsoft', 'word', 'excel', 'powerpoint'])

        print(f"Microsoft PDF: {'YES' if is_microsoft else 'NO'}")

        # Test pymupdf4llm
        pymupdf_success, pymupdf_len, pymupdf_preview = test_pymupdf4llm(pdf_path)
        print(f"pymupdf4llm: {'✅ Success' if pymupdf_success else '❌ Failed'} ({pymupdf_len} chars)")
        if pymupdf_success:
            print(f"  Preview: {pymupdf_preview}")
        else:
            print(f"  Error: {pymupdf_preview}")

        # Test PyPDF2
        pypdf_success, pypdf_len, pypdf_preview = test_pypdf2(pdf_path)
        print(f"PyPDF2: {'✅ Success' if pypdf_success else '❌ Failed'} ({pypdf_len} chars)")
        if pypdf_success:
            print(f"  Preview: {pypdf_preview}")
        else:
            print(f"  Error: {pypdf_preview}")

        results.append({
            'filename': pdf_path.name,
            'creator': creator,
            'producer': producer,
            'is_microsoft': is_microsoft,
            'pymupdf4llm_works': pymupdf_success,
            'pypdf2_works': pypdf_success,
            'pymupdf4llm_content_length': pymupdf_len,
            'pypdf2_content_length': pypdf_len
        })

    # Summary
    print(f"\n{'='*80}")
    print("📊 SUMMARY")
    print(f"{'='*80}")

    total_pdfs = len(results)
    microsoft_pdfs = sum(1 for r in results if r['is_microsoft'])
    pymupdf_working = sum(1 for r in results if r['pymupdf4llm_works'])
    pypdf_working = sum(1 for r in results if r['pypdf2_works'])

    print(f"Total PDFs: {total_pdfs}")
    print(f"Microsoft PDFs: {microsoft_pdfs}")
    print(f"pymupdf4llm working: {pymupdf_working}/{total_pdfs}")
    print(f"PyPDF2 working: {pypdf_working}/{total_pdfs}")

    # Recommendations
    print(f"\n💡 RECOMMENDATIONS:")
    if microsoft_pdfs > 0:
        print(f"• {microsoft_pdfs} Microsoft-generated PDFs detected")
        print("• Consider preprocessing with pymupdf4llm before CocoIndex")

    failed_pdfs = [r for r in results if not r['pymupdf4llm_works']]
    if failed_pdfs:
        print(f"• {len(failed_pdfs)} PDFs failed with pymupdf4llm:")
        for pdf in failed_pdfs:
            print(f"  - {pdf['filename']}")

    return results


if __name__ == "__main__":
    results = diagnose_all_pdfs()