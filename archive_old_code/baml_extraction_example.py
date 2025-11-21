"""
Example of how to replace the current OpenAI extraction with BAML-based extraction.

This approach solves the field name mismatch issue (lines 1028-1033 in document_extraction_service.py)
by using BAML's structured schema enforcement.
"""

from baml_client import b
from baml_client.types import ShippingStemDocument, TableOrientation
import asyncio
import logging

logger = logging.getLogger(__name__)

async def extract_shipping_data_with_baml(text_content: str, filename: str, document_title: str = None):
    """
    BAML-based extraction that replaces the problematic OpenAI approach.

    This eliminates the need for lines 1028-1033 in document_extraction_service.py:

    OLD APPROACH (problematic):
    ```python
    # Look for entries in various possible field names
    for entries_field in ['entries', 'stem_entries', 'shipping_entries', 'data']:
        if entries_field in structured_data:
            entries = structured_data[entries_field]
            break
    ```

    NEW APPROACH (BAML):
    - BAML enforces the schema automatically
    - Returns typed objects, not dictionaries
    - No field name guessing required
    - Built-in validation and type conversion
    """

    logger.info(f"🔍 BAML Step 1: Detecting table orientation for {filename}")

    # Step 1: Detect table orientation using existing BAML function
    orientation_result: TableOrientation = await b.DetectTableOrientation(
        document_text=text_content,
        filename=filename
    )

    logger.info(f"📊 Table orientation detected: {orientation_result.orientation} "
               f"(confidence: {orientation_result.confidence})")

    # Step 2: Extract structured data using BAML function with type safety
    logger.info(f"🔍 BAML Step 2: Extracting shipping data with structured schema")

    shipping_document: ShippingStemDocument = await b.ExtractShippingData(
        document_text=text_content,
        document_title=document_title or filename,
        table_orientation=orientation_result.orientation
    )

    logger.info(f"✅ BAML extraction completed: {len(shipping_document.stem_entries)} entries found")

    return shipping_document, orientation_result

def replace_openai_extraction_with_baml():
    """
    Shows how to replace the OpenAI extraction section (lines 976-1070)
    in document_extraction_service.py with BAML approach.
    """

    replacement_code = '''
    # BAML REPLACEMENT for lines 976-1070 in document_extraction_service.py

    try:
        from baml_client import b
        from baml_client.types import ShippingStemDocument, TableOrientation

        # Read the text content
        with open(temp_file_path, 'r', encoding='utf-8') as f:
            text_content = f.read()

        logger.info(f"🤖 Step 6: Processing text with BAML for {filename}")

        # Use BAML for structured extraction (replaces OpenAI direct call)
        shipping_document, orientation_result = await extract_shipping_data_with_baml(
            text_content=text_content,
            filename=filename,
            document_title=None  # Let BAML extract the title
        )

        # Convert BAML types to expected format
        entries = []
        for stem_entry in shipping_document.stem_entries:
            entry_dict = {
                'vessel_name': stem_entry.vessel_name,
                'port_name': stem_entry.port_name,
                'commodity': stem_entry.commodity,
                'tonnage': stem_entry.tonnage,
                'eta': stem_entry.eta,
                'etd': stem_entry.etd,
                'exporter': stem_entry.exporter,
                'agent': stem_entry.agent,
                'status': stem_entry.status,
                'berth': stem_entry.berth,
                'reference': stem_entry.reference
            }
            entries.append(entry_dict)

        logger.info(f"✅ Step 7: Successfully extracted {len(entries)} entries from {filename}")

        # Add table orientation metadata
        table_orientation_metadata = {
            "orientation": orientation_result.orientation,
            "confidence": orientation_result.confidence,
            "reasoning": orientation_result.reasoning,
            "detected_patterns": orientation_result.detected_patterns,
            "filename": filename,
            "detection_method": "baml_llm"
        }

        # Skip the problematic lines 1028-1033 entirely - no field name guessing needed!
        # BAML already returns the data in the correct structure

    except Exception as e:
        logger.error(f"❌ BAML extraction failed for {filename}: {str(e)}")
        # Fallback to original approach if needed
        raise e
    '''

    return replacement_code

# Key advantages of BAML approach:

"""
ADVANTAGES OF BAML REPLACEMENT:

1. SCHEMA ENFORCEMENT:
   - BAML enforces the ShippingStemDocument schema automatically
   - No need to guess field names like 'entries', 'stem_entries', 'data'
   - Type-safe extraction with Pydantic models

2. NO FIELD NAME MISMATCH:
   - The problem in lines 1028-1033 where we search for various field names is eliminated
   - BAML returns properly structured ShippingStemDocument objects
   - Direct access to shipping_document.stem_entries (no guessing)

3. INTEGRATED ORIENTATION DETECTION:
   - Combines table orientation detection with extraction
   - Passes orientation context to extraction function
   - Better handling of column-oriented vs row-oriented tables

4. BETTER ERROR HANDLING:
   - Type validation built-in
   - Clear error messages from BAML
   - No JSON parsing errors from malformed responses

5. CLEANER CODE:
   - Removes the complex prompt construction (lines 983-1002)
   - Removes JSON parsing logic (lines 1015-1025)
   - Removes field validation code (lines 1035-1070)
   - All handled by BAML's schema enforcement

CURRENT PROBLEM (lines 1028-1033):
```python
# Extract entries from the structured data
entries = []
if isinstance(structured_data, dict):
    # Look for entries in various possible field names
    for entries_field in ['entries', 'stem_entries', 'shipping_entries', 'data']:
        if entries_field in structured_data:
            entries = structured_data[entries_field]
            break
```

BAML SOLUTION:
```python
# Direct access to structured data - no field name guessing!
shipping_document = await b.ExtractShippingData(...)
entries = [entry.__dict__ for entry in shipping_document.stem_entries]
```
"""

if __name__ == "__main__":
    print("This file demonstrates how BAML would replace the current extraction approach.")
    print("Key benefits: Type safety, schema enforcement, no field name mismatch issues.")