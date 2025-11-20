// BAML Configuration for Document Processing

generator PythonPydantic {
    output_type python/pydantic
    output_dir "../"
    version "0.211.1"
}

client OpenAI {
    provider openai
    options {
        model gpt-4o
        api_key env.OPENAI_API_KEY
    }
}

// Table orientation detection structure
class TableOrientation {
    orientation string  // "rows" | "columns" | "unknown"
    confidence float    // 0.0 to 1.0
    reasoning string    // Brief explanation of the decision
    detected_patterns string[]  // Specific patterns found
}

// Function to detect document table orientation
function DetectTableOrientation(
    document_text: string,
    filename: string?
) -> TableOrientation {
    client OpenAI

    prompt #"
    You are an expert at analyzing document structure and table orientation.

    Analyze the following document text and determine if the tabular data is organized in ROWS or COLUMNS.

    Document ({{ filename or "unknown" }}):
    {{ document_text }}

    ORIENTATION DEFINITIONS:
    - ROWS: Each horizontal line represents one complete entity/record (traditional table format)
      Example: "col1, col2, col3, colx"
               "item1.1, item1.2, item1.3, item1.x"
               "item2.1, item2.2, item2.3, item2.x"
               "itemx.1, itemx.2, itemx.3, itemx.x"

    - COLUMNS: Each horizontal line contains data for MULTIPLE entities arranged side-by-side
      Example: "col1, item1.1, item2.1, itemx.1"
               "col2, item1.2, item2.2, itemx.2"
               "colx, item1.x, item2.x, itemx.x"

    ANALYSIS CRITERIA:
    1. Look for multiple entity identifiers on the same line
    2. Check for multiple reference numbers/IDs on the same line
    3. Examine if field labels are followed by multiple values
    4. Identify repeating patterns that suggest column structure
    5. Assess overall document layout and data organization

    CONFIDENCE SCORING:
    - 1.0: Very clear evidence of the orientation
    - 0.8: Strong evidence with minor ambiguity
    - 0.6: Moderate evidence, some uncertainty
    - 0.4: Weak evidence, significant uncertainty
    - 0.2: Very weak evidence
    - 0.0: No clear evidence, completely ambiguous

    Provide your analysis with specific reasoning about the patterns you observed.

    {{ ctx.output_format }}
    "#
}