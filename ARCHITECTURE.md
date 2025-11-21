# CocoIndex Document Extraction Architecture

## Desired Architecture (Target State)

```mermaid
graph TD
    A[PDF Documents] --> B[PDF Sanitization Step]
    B --> C[PDF to Markdown Conversion]
    C --> D[Table Orientation Detection - BAML Step]
    D --> E[CocoIndex Chunking & Embedding]
    E --> F[RAG-based Data Extraction - BAML Step]
    F --> G[Pydantic Model Serialization]
    G --> H[JSON Output]

    %% Step Function Pipeline
    subgraph "Step Function Pipeline"
        S1[sanitize_pdf_step]
        S2[pdf_to_markdown_step]
        S3[detect_orientation_step]
        S4[cocoindex_embedding_step]
        S5[baml_extraction_step]
        S6[serialization_step]

        S1 --> S2
        S2 --> S3
        S3 --> S4
        S4 --> S5
        S5 --> S6
    end

    %% BAML Integration Points
    subgraph "BAML Functions"
        BF1[DetectTableOrientation]
        BF2[ExtractShippingData]
        BF3[Pydantic Type Enforcement]
    end

    D --> BF1
    F --> BF2
    F --> BF3
```

## Current Implementation vs Desired State

```mermaid
graph TD
    subgraph "Current (Broken)"
        CA[PDF] --> CB[Direct Text Extract]
        CB --> CC[Mixed BAML/CocoIndex]
        CC --> CD[Data Flow Bug]
        CD --> CE[Empty JSON]
    end

    subgraph "Desired (Target)"
        DA[PDF] --> DB[Sanitize for MS-generated]
        DB --> DC[Convert to Markdown]
        DC --> DD[BAML Orientation Detection]
        DD --> DE[CocoIndex RAG Processing]
        DE --> DF[BAML Structured Extraction]
        DF --> DG[Pydantic Serialization]
        DG --> DH[Populated JSON]
    end
```

## Implementation Gap Analysis

### Current System Issues

1. **Missing PDF Sanitization**: No handling for Microsoft-generated PDFs
2. **No Markdown Conversion**: Direct text extraction instead of structured MD
3. **Incorrect Pipeline Order**: BAML mixed with CocoIndex instead of clear separation
4. **Missing Step Functions**: Monolithic processing instead of chainable steps
5. **Data Flow Bug**: BAML results not reaching final JSON output

### Required Step Functions (Target Architecture)

```python
# Step 1: PDF Sanitization
def sanitize_pdf_step(pdf_path: str) -> str:
    """Sanitize Microsoft-generated PDFs for better processing"""
    pass

# Step 2: PDF to Markdown Conversion
def pdf_to_markdown_step(pdf_path: str) -> str:
    """Convert sanitized PDF to structured Markdown"""
    pass

# Step 3: Table Orientation Detection
def detect_orientation_step(markdown_content: str) -> TableOrientation:
    """Use BAML to detect table orientation (ROW/COLUMN)"""
    pass

# Step 4: CocoIndex Processing
def cocoindex_embedding_step(markdown_content: str, orientation: TableOrientation) -> EmbeddingContext:
    """Chunk and embed markdown content for RAG"""
    pass

# Step 5: BAML Data Extraction
def baml_extraction_step(embedding_context: EmbeddingContext, orientation: TableOrientation) -> ShippingStemDocument:
    """Extract structured data using BAML with RAG context"""
    pass

# Step 6: Serialization
def serialization_step(shipping_doc: ShippingStemDocument) -> dict:
    """Convert Pydantic model to JSON-serializable dict"""
    pass
```

### Pipeline Orchestration

```python
def document_processing_pipeline(pdf_path: str) -> dict:
    """Chainable step function pipeline"""

    # Step 1: Sanitize PDF (especially MS-generated)
    sanitized_pdf = sanitize_pdf_step(pdf_path)

    # Step 2: Convert to structured Markdown
    markdown_content = pdf_to_markdown_step(sanitized_pdf)

    # Step 3: Detect table orientation using BAML
    orientation = detect_orientation_step(markdown_content)

    # Step 4: Process with CocoIndex (chunking + embedding)
    embedding_context = cocoindex_embedding_step(markdown_content, orientation)

    # Step 5: Extract data using BAML + RAG
    shipping_document = baml_extraction_step(embedding_context, orientation)

    # Step 6: Serialize to JSON
    result = serialization_step(shipping_document)

    return result
```

## BAML Schema Definition

```mermaid
classDiagram
    class TableOrientation {
        +string orientation
        +float confidence
        +string reasoning
        +string[] detected_patterns
    }

    class ShippingStemEntry {
        +string vessel_name
        +string port_name
        +string commodity
        +string tonnage
        +string eta
        +string etd
        +string exporter
        +string agent
        +string status
        +string berth
        +string reference
    }

    class ShippingStemDocument {
        +string document_title
        +string stem_period
        +string port_authority
        +int total_entries
        +ShippingStemEntry[] stem_entries
    }

    ShippingStemDocument --> ShippingStemEntry
```

## File Structure

```
/Volumes/WD Green/dev/git/cocoindex/
├── usecase1.py                     # ETL pipeline entry point
├── document_extraction_service.py   # Core extraction logic
├── baml_src/
│   └── main.baml                   # BAML schema and functions
├── baml_client/                    # Generated BAML client
├── baml_extraction_example.py      # BAML integration example
└── extraction_results_*.json       # Output files (currently empty)
```

## Key Components

### 1. Table Orientation Detection
- **Purpose**: Determines if data is organized in rows or columns
- **Implementation**: BAML DetectTableOrientation function
- **Accuracy**: 1.0 confidence on all test documents
- **Status**: ✅ Working correctly

### 2. Structured Data Extraction
- **Purpose**: Extracts shipping data with type safety
- **Implementation**: BAML ExtractShippingData function
- **Schema**: Enforces ShippingStemDocument structure
- **Status**: ✅ Working correctly (logs show successful extraction)

### 3. Data Flow Integration
- **Purpose**: Convert BAML results to final JSON format
- **Implementation**: Type conversion in document_extraction_service.py
- **Status**: ❌ Currently broken - data not appearing in final output

## Critical Bug Location

The issue is in the data flow between:
```python
# BAML extraction (working)
shipping_document, orientation_result = extract_shipping_data_with_baml(...)

# Data conversion (suspected issue)
entries = []
for stem_entry in shipping_document.stem_entries:
    entry_dict = {...}
    entries.append(entry_dict)

# Final output formatting (broken)
"shipping_data": entries  # Results in empty arrays
```

## Resolution Requirements

To fix this architecture, investigation needed on:
1. Exception handling in BAML integration
2. Data type compatibility between BAML and JSON serialization
3. Error paths that might cause fallback to empty results
4. Service layer result processing logic

The BAML integration represents a significant improvement in extraction reliability and type safety, but requires completing the data flow integration to deliver working results.