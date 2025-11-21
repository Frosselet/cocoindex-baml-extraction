// BAML Configuration for Document Processing

generator PythonPydantic {
    output_type python/pydantic
    output_dir "../"
    version "0.206.1"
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

// Shipping data extraction structures
class ShippingStemEntry {
    vessel_name string
    port_name string
    commodity string
    tonnage string
    eta string  // Estimated Time of Arrival
    etd string  // Estimated Time of Departure
    exporter string
    agent string
    status string
    berth string
    reference string
}

class ShippingStemDocument {
    document_title string
    stem_period string  // Date range or period this stem covers
    port_authority string  // CBH, Bunge, GCOP, etc.
    total_entries int
    stem_entries ShippingStemEntry[]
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

// Function to extract shipping manifest data using structured schema
function ExtractShippingData(
    document_text: string,
    document_title: string?,
    table_orientation: string?
) -> ShippingStemDocument {
    client OpenAI

    prompt #"
    You are an expert at extracting structured shipping manifest data from documents.

    Document Title: {{ document_title or "Unknown" }}
    Table Orientation: {{ table_orientation or "auto-detect" }}

    Document Text:
    {{ document_text }}

    EXTRACTION INSTRUCTIONS:
    Extract all shipping/vessel entries from this document. For each vessel/cargo operation, extract:

    - vessel_name: Name of the ship/vessel
    - port_name: Port where operation occurs
    - commodity: Type of cargo (wheat, barley, canola, etc.)
    - tonnage: Weight/quantity of cargo (include units)
    - eta: Estimated Time of Arrival (date/time)
    - etd: Estimated Time of Departure (date/time)
    - exporter: Company exporting the cargo
    - agent: Shipping agent or representative
    - status: Current status (loading, completed, scheduled, etc.)
    - berth: Berth number or location at port
    - reference: Any reference number or identifier

    DOCUMENT METADATA:
    - document_title: Extract or use the provided title
    - stem_period: Date range this document covers
    - port_authority: Organization that issued this document (CBH, Bunge, etc.)
    - total_entries: Count of vessel entries found

    IMPORTANT NOTES:
    - If table orientation is "columns", each line contains data for multiple vessels side-by-side
    - If table orientation is "rows", each line represents one complete vessel entry
    - Extract ALL entries, even if some fields are missing or empty
    - Use consistent date formats and preserve all available information
    - If a field is not found, use an empty string ""

    Return the complete document structure with all entries.

    {{ ctx.output_format }}
    "#
}

// Dynamic data structure for user-specified columns
class DynamicDataEntry {
    data_fields map<string, string>  // Key-value pairs for any user-specified columns
}

class DynamicDocument {
    document_title string
    document_source string
    total_entries int
    column_specifications string  // Description of what columns were requested
    data_entries DynamicDataEntry[]
}

// Function to extract data using user-specified column definitions
function ExtractDynamicData(
    document_text: string,
    column_specifications: string,
    document_title: string?
) -> DynamicDocument {
    client OpenAI

    prompt #"
    You are an expert at extracting structured data from documents according to user specifications.

    COLUMN SPECIFICATIONS:
    The user has requested the following columns to be extracted:
    {{ column_specifications }}

    DOCUMENT TO ANALYZE:
    {{ document_text }}

    EXTRACTION INSTRUCTIONS:
    1. Find ALL records/entries in the document that match the requested column structure
    2. For each record, extract the data according to the column specifications
    3. If a column is not found for a specific record, use an empty string ""
    4. Be consistent with data formats (dates, numbers, text)
    5. Extract every available record - don't miss any entries

    IMPORTANT NOTES:
    - Look for tabular data, lists, or structured information
    - Each record should be one complete entity (e.g., one shipment, one transaction, one entry)
    - Pay attention to table orientation (rows vs columns) and extract accordingly
    - Include ALL entries found in the document
    - Use the exact column names specified by the user as keys in data_fields

    Document Title: {{ document_title or "Unknown Document" }}

    {{ ctx.output_format }}
    "#
}