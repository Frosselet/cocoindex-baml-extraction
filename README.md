# CocoIndex Document Extraction Service

## 🎯 What This Project Does

A **production-ready document extraction pipeline** that combines **BAML (Boundary AI)** structured extraction with **CocoIndex RAG capabilities** to extract structured data from complex PDF documents.

**Core Innovation**: Hybrid pipeline that uses BAML for type-safe LLM operations and CocoIndex for semantic chunking and embedding-based context enhancement.

## 🏗️ Architecture Overview

```mermaid
graph TD
    A[PDF Documents] --> B[PDF Sanitization]
    B --> C[Markdown Conversion]
    C --> D[Table Orientation Detection]
    D --> E[CocoIndex Embedding & RAG]
    E --> F[BAML Structured Extraction]
    F --> G[Type-Safe JSON Output]

    subgraph "BAML Functions"
        D --> D1[DetectTableOrientation]
        F --> F1[ExtractShippingData]
        F --> F2[ExtractDynamicData]
    end

    subgraph "Step Functions"
        S1[sanitize_pdf_step]
        S2[pdf_to_markdown_step]
        S3[detect_orientation_step]
        S4[cocoindex_embedding_step]
        S5[baml_extraction_step]
        S6[json_serialization_step]
    end
```

## 🚀 Quick Start

### 1. Database Setup (PostgreSQL + pgvector)

**Option A: Docker (Recommended)**
```bash
# Start PostgreSQL with pgvector extension
docker-compose up -d

# Verify database is running
docker ps | grep cocoindex-postgres

# Check pgvector extension is enabled
docker exec cocoindex-postgres psql -U cocoindex -d cocoindex -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
```

**Option B: Manual PostgreSQL Setup**
```bash
# Install PostgreSQL with pgvector extension
# Then create database:
createdb -U postgres cocoindex
psql -U postgres -d cocoindex -c "CREATE USER cocoindex WITH PASSWORD 'cocoindex';"
psql -U postgres -d cocoindex -c "GRANT ALL PRIVILEGES ON DATABASE cocoindex TO cocoindex;"
psql -U cocoindex -d cocoindex -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### 2. Application Setup

```bash
# Install Python dependencies
pip install -r requirements.txt

# Setup environment variables
cp .env.example .env
# Edit .env file with your OpenAI API key:
# OPENAI_API_KEY=sk-proj-your-actual-api-key-here

# Generate BAML client (if needed)
cd baml_src && baml build
```

### 3. Run Document Extraction

**Async Pipeline (Recommended)**:
```bash
python3 test_async_pdfs.py
```

**Single Document Test**:
```bash
python3 test_async_pdfs.py --max-pdfs 1
```

**Process All PDFs**:
```bash
python3 test_async_pdfs.py --all-pdfs
```

### 4. View Results

Results are saved in timestamped directories:
```
outputs/test_runs/2025-11-21_HH-MM-SS_async_test/
├── json_results/           # Final extracted data
├── markdown_output/        # Converted markdown
├── logs/                   # Processing logs
└── async_test_summary.json # Run summary
```

## 📊 Current Performance

**Latest Test Run Results:**
- ✅ **100% success rate** on shipping manifests
- ✅ **~20-30 seconds per document** (including LLM processing)
- ✅ **Type-safe extraction** with Pydantic validation
- ✅ **Multi-page PDF support** with proper chunking
- ✅ **Automatic table orientation detection**

**Example Output Structure:**
```json
{
  "source_file": "inputs/shipping-stem-example.pdf",
  "shipping_data": [
    {
      "vessel_name": "MV OCEAN EMERALD",
      "port_name": "Geelong",
      "commodity": "WHEAT",
      "tonnage": "36,000.00",
      "eta": "23/09/2025 3:00",
      "etd": "1/10/2025 TBA",
      "exporter": "RIORDAN GROUP PTY LTD",
      "status": "completed",
      "reference": "24341"
    }
  ]
}
```

## 🛠️ Core Components

### BAML Integration (`baml_src/main.baml`)
- **DetectTableOrientation**: Analyzes document structure (ROW/COLUMN orientation)
- **ExtractShippingData**: Structured extraction for shipping manifests
- **ExtractDynamicData**: User-defined schema extraction (experimental)

### Step Functions (`src/steps/`)
- **pdf_sanitization.py**: Microsoft PDF preprocessing
- **pdf_to_markdown.py**: PyMuPDF4LLM conversion
- **orientation_detection.py**: BAML table orientation detection
- **cocoindex_embedding.py**: Semantic chunking and embedding
- **baml_extraction.py**: BAML-based data extraction
- **async_baml_operations.py**: Async pipeline orchestration

### Test Scripts
- **test_async_pdfs.py**: Main testing pipeline (recommended)
- **test_dynamic_extraction.py**: Dynamic schema testing (experimental)
- **test_shipping_extraction.py**: Hardcoded schema testing

## 📋 Supported Document Types

### Production Ready
- ✅ **Shipping Manifests**: Vessel schedules, cargo information
- ✅ **Loading Statements**: Port operations, tonnage data
- ✅ **Stem Documents**: Multi-port shipping schedules

### Experimental (Dynamic Schema)
- 🧪 **Financial Transactions**: Custom column specifications
- 🧪 **Contact Information**: User-defined field extraction
- 🧪 **Custom Tables**: Any tabular data with user schema

## 🔧 Configuration

### Environment Variables (`.env`)
```bash
# Required
OPENAI_API_KEY=sk-proj-your-openai-key-here
COCOINDEX_DATABASE_URL=postgresql://user:pass@localhost:5432/cocoindex

# Optional
CHUNK_SIZE=4000
RELATIONSHIP_CONFIDENCE_THRESHOLD=0.7
```

### BAML Configuration (`baml_src/main.baml`)
```toml
generator PythonPydantic {
    output_type python/pydantic
    output_dir "../"
    version "0.206.1"  # VS Code extension compatibility
}

client OpenAI {
    provider openai
    options {
        model gpt-4o
        api_key env.OPENAI_API_KEY
    }
}
```

## 📖 Documentation

- **[ARCHITECTURE.md](./ARCHITECTURE.md)**: Detailed system architecture
- **[COCOINDEX_WALKTHROUGH.md](./COCOINDEX_WALKTHROUGH.md)**: Step-by-step processing guide
- **[CLAUDE_PLAYBOOK.md](./CLAUDE_PLAYBOOK.md)**: Development patterns and debugging

## 🧪 Testing & Development

### Run Tests
```bash
# Full test suite (all PDFs)
python3 test_async_pdfs.py --all-pdfs

# Debug single document
python3 test_async_pdfs.py --max-pdfs 1

# Test specific schema
python3 test_dynamic_extraction.py --schema shipping
```

### Add New Document Types

1. **Define BAML Schema** in `baml_src/main.baml`:
```baml
class YourDocumentType {
    field1 string
    field2 number
    // ...
}

function ExtractYourData(
    document_text: string,
    document_title: string?
) -> YourDocumentType {
    // extraction logic
}
```

2. **Create Step Function** in `src/steps/your_extraction.py`
3. **Add Test Script** following `test_async_pdfs.py` pattern

### Docker Troubleshooting

**Database Connection Issues:**
```bash
# Check if PostgreSQL container is running
docker ps | grep cocoindex-postgres

# Check container logs
docker logs cocoindex-postgres

# Restart the database
docker-compose down && docker-compose up -d

# Test database connection
docker exec cocoindex-postgres psql -U cocoindex -d cocoindex -c "SELECT version();"

# Verify pgvector extension
docker exec cocoindex-postgres psql -U cocoindex -d cocoindex -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
```

**Port Conflicts:**
```bash
# If port 5432 is already in use, modify docker-compose.yml:
# ports:
#   - "5433:5432"  # Change host port
#
# Then update .env:
# COCOINDEX_DATABASE_URL=postgresql://cocoindex:cocoindex@localhost:5433/cocoindex
```

**Docker Installation:**
- **macOS**: Install [Docker Desktop](https://docs.docker.com/desktop/install/mac-install/)
- **Linux**: Install [Docker Engine](https://docs.docker.com/engine/install/)
- **Windows**: Install [Docker Desktop](https://docs.docker.com/desktop/install/windows-install/)

### Application Debugging

- **BAML Logs**: Check console output for extraction details
- **Processing Logs**: `outputs/test_runs/.../logs/`
- **Markdown Output**: `outputs/test_runs/.../markdown_output/`
- **Error Handling**: All steps include comprehensive error logging

## 📈 Roadmap

### Current Focus
- 🔄 **Dynamic Schema System**: User-defined extraction schemas
- 🔄 **Multi-Document Support**: Batch processing improvements
- 🔄 **Performance Optimization**: Parallel processing and caching

### Future Enhancements
- 📋 **Additional Document Types**: Invoices, contracts, reports
- 🔐 **Security Features**: Document sanitization and PII detection
- 📊 **Analytics Dashboard**: Extraction metrics and monitoring
- 🌐 **API Service**: REST API for document processing

## 🤝 Contributing

1. **Setup Development Environment**:
   ```bash
   git clone <repo>
   cd cocoindex
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```

2. **Test Your Changes**:
   ```bash
   python3 test_async_pdfs.py
   ```

3. **Update Documentation** if adding new features

## 📄 License

[Add your license here]

---

**🎯 Ready to extract structured data from your complex PDFs? Start with `python3 test_async_pdfs.py`**