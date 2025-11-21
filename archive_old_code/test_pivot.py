#!/usr/bin/env python3
"""
Direct test of pivot functionality with document_1.txt
"""

from document_extraction_service import detect_table_orientation_baml, pivot_column_to_row_format
import os


def test_pivot_functionality():
    """Test the pivot functionality directly with document_1.txt"""

    # Read document_1.txt
    file_path = "/Volumes/WD Green/dev/git/cocoindex/pdf_text_converted/document_1.txt"
    print(f"📁 Reading file: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    print(f"✅ File loaded: {len(content)} characters")

    # Test BAML orientation detection
    print("\n🔍 Testing BAML orientation detection...")
    orientation_result = detect_table_orientation_baml(content, "document_1.txt")

    print(f"📊 Orientation: {orientation_result['orientation']}")
    print(f"📊 Confidence: {orientation_result['confidence']:.2f}")
    print(f"🧠 Reasoning: {orientation_result['reasoning']}")
    print(f"🔍 Patterns: {orientation_result.get('detected_patterns', [])}")

    # Test pivot functionality if detected as columns
    if orientation_result['orientation'] == 'columns':
        print("\n🔄 Testing pivot functionality...")
        pivoted_content = pivot_column_to_row_format(content, "document_1.txt")
        print(f"✅ Pivoted content length: {len(pivoted_content)} characters")

        # Show first 500 characters of pivoted content
        print("\n📝 Pivoted content preview:")
        print("=" * 50)
        print(pivoted_content[:500] + "..." if len(pivoted_content) > 500 else pivoted_content)
        print("=" * 50)
    else:
        print(f"⚠️ Document detected as '{orientation_result['orientation']}' - no pivot needed")


if __name__ == "__main__":
    print("🧪 Testing Pivot Functionality with document_1.txt")
    print("=" * 60)

    os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")
    test_pivot_functionality()