"""
Test BAML PDF Extraction
"""

import os
import pymupdf4llm
from baml_client.sync_client import b


def test_pdf_extraction():
    """
    Test the core extraction functionality
    """
    print("🧪 Testing BAML PDF Extraction")
    print("="*50)

    # Load API key from .env
    if not os.getenv("OPENAI_API_KEY"):
        print("📂 Loading API key from .env...")
        env_file = ".env"
        if os.path.exists(env_file):
            with open(env_file) as f:
                for line in f:
                    if line.startswith('OPENAI_API_KEY='):
                        key = line.split('=', 1)[1].strip()
                        os.environ['OPENAI_API_KEY'] = key
                        print("✅ API key loaded")
                        break

    # Test PDF extraction
    pdf_path = "pdf_documents/shipping-stem-2025-11-13.pdf"

    if not os.path.exists(pdf_path):
        print(f"❌ PDF not found at {pdf_path}")
        return

    try:
        # Extract PDF as markdown
        print("\n📄 Step 1: Extracting PDF content as markdown...")
        markdown_content = pymupdf4llm.to_markdown(pdf_path)
        print(f"✅ Extracted {len(markdown_content):,} characters")

        # Show a sample of the content
        print(f"📝 Sample content (first 200 chars):")
        print(f"   {repr(markdown_content[:200])}...")

        # Test BAML extraction
        print(f"\n🤖 Step 2: Testing BAML structured extraction...")

        # Use first 4000 characters to stay within API limits
        chunk = markdown_content[:4000]

        if not os.getenv("OPENAI_API_KEY"):
            print("❌ OPENAI_API_KEY not found!")
            return

        print(f"   Sending {len(chunk):,} characters to BAML...")

        # Extract structured data
        result = b.ExtractShippingData(
            document_chunk=chunk,
            context="Dense shipping schedule document - test extraction"
        )

        print("✅ BAML extraction completed successfully!")

        # Process results
        if hasattr(result, 'model_dump'):
            data = result.model_dump()
            print(f"\n📊 Step 3: Analyzing results...")
            print(f"   Data type: {type(result)}")
            print(f"   Keys found: {list(data.keys())}")

            # Show extracted information
            if 'document_title' in data and data['document_title']:
                print(f"   📋 Document Title: {data['document_title']}")

            if 'reporting_period' in data and data['reporting_period']:
                print(f"   📅 Reporting Period: {data['reporting_period']}")

            if 'port_name' in data and data['port_name']:
                print(f"   🚢 Port Name: {data['port_name']}")

            if 'schedules' in data and data['schedules']:
                schedules = data['schedules']
                print(f"   📊 Schedule Entries: {len(schedules)}")

                # Show first schedule entry
                if schedules:
                    first_schedule = schedules[0]
                    print(f"   📝 Sample Schedule:")
                    for key, value in first_schedule.items():
                        if value:
                            print(f"      {key}: {value}")

            if 'key_insights' in data and data['key_insights']:
                print(f"   💡 Key Insights: {len(data['key_insights'])}")
                for i, insight in enumerate(data['key_insights'][:3]):  # Show first 3
                    print(f"      {i+1}. {insight}")

            print(f"\n🎯 SUCCESS: BAML successfully extracted structured data!")
            print(f"   This approach can handle the complex shipping PDF layout")
            print(f"   that traditional table parsers cannot process.")

        else:
            print(f"⚠️  Unexpected result format: {result}")

    except Exception as e:
        print(f"❌ Error during extraction: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_pdf_extraction()