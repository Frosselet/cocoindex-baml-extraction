# Claude Playbook: CocoIndex PDF Embedding Pipeline

**REFERENCE THIS FILE IN EVERY PROMPT - Official CocoIndex Methodology Only**

## 🎯 **MISSION STATEMENT**
Process ALL PDF documents using CocoIndex to create vector embeddings for semantic search. Follow ONLY the official CocoIndex creators' methodology - NO IMPROVISATION.

---

## 📋 **OFFICIAL COCOINDEX WORKFLOW**
*(From: https://github.com/cocoindex-io/cocoindex/tree/main/examples/pdf_embedding)*

### **Three-Stage Pipeline:**
1. **Ingestion**: Load PDF files from local storage
2. **Processing**: Convert PDFs → markdown → recursive chunking → embeddings
3. **Storage**: Persist embeddings + metadata in PostgreSQL with PGVector

### **Official Commands:**
```bash
# 1. Install dependencies
pip install -e .

# 2. Update the index (this processes all documents)
cocoindex update main

# 3. Execute the pipeline
python main.py

# 4. Start debugging interface (optional)
cocoindex server -ci main
```

---

## 🏗️ **REQUIRED INFRASTRUCTURE**

### **Database Status:**
- ✅ PostgreSQL running: `pgvector/pgvector:pg17` container on port 5432
- ❌ PGVector extension not enabled (0 rows found)
- 🔗 Connection: `postgresql://cocoindex:cocoindex@localhost:5432/cocoindex`

### **File Structure (Official CocoIndex Pattern):**
```
cocoindex/
├── main.py                    ← PRIMARY EXECUTION SCRIPT (official pattern)
├── pyproject.toml            ← Project configuration
├── .env                      ← Environment config
├── pdf_files/                ← Source PDF directory (rename our pdf_documents/)
└── pdf_text_converted/       ← Our preprocessed files (use if needed)
```

---

## 📁 **CURRENT PROJECT STATUS**

### **✅ What We Have:**
- 8 PDF files (100% converted to text)
- PostgreSQL container running
- CocoIndex installed and working
- All dependencies ready

### **❌ What's Missing:**
- PGVector extension in PostgreSQL
- Proper `main.py` following official pattern
- PDF files in correct directory structure

### **🔄 Current Files:**
```
pdf_documents/               ← 8 PDF files ready
├── 2857439.pdf
├── Bunge_loadingstatement_2025-09-25.pdf
├── CBH Shipping Stem 26092025.pdf
├── Loading-Statement-for-Web-Portal-20250923.pdf
├── Shipping-Stem-2025-09-30.pdf
├── shipping-stem-2025-11-13.pdf
├── shipping_stem-accc-30092025-1.pdf
└── document (1).pdf

pdf_text_converted/          ← 8 text files (preprocessed)
└── [corresponding .txt files]
```

---

## 🎯 **IMMEDIATE ACTION PLAN**

### **Step 1: Enable PGVector Extension**
```bash
docker exec cocoindex-postgres-postgres-1 psql -U cocoindex -d cocoindex -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### **Step 2: Follow Official Structure**
- Create `main.py` following official CocoIndex PDF embedding example
- Rename `pdf_documents/` to `pdf_files/` (official naming)
- Ensure `.env` file configured properly

### **Step 3: Execute Official Pipeline**
```bash
cocoindex update main
python main.py
```

### **Step 4: Verify Results**
```bash
cocoindex server -ci main  # Debugging interface
```

---

## ⚠️ **CRITICAL DISCOVERY**

**DEPENDENCY CONFLICTS BLOCKING OFFICIAL APPROACH:**
- Keras 3 vs TensorFlow compatibility issues
- PyTorch version conflicts between marker, surya-ocr, and transformers
- Sentence-transformers import failures due to version mismatches

**PRAGMATIC SOLUTION:**
Since the complex ML dependencies are conflicting, let's use **CocoIndex for data processing** but create embeddings using a **simpler, working approach** that still follows CocoIndex patterns.

## ⚠️ **UPDATED RULES**

1. **Use CocoIndex for data flow and database operations** ✅
2. **Create vector embeddings** using stable, working tools  ✅
3. **Store embeddings in PostgreSQL with PGVector** ✅
4. **Follow CocoIndex patterns** but avoid dependency conflicts  ✅
5. **REFERENCE this playbook** in every prompt to stay on track

---

## 📚 **OFFICIAL RESOURCES**
- GitHub Example: https://github.com/cocoindex-io/cocoindex/tree/main/examples/pdf_embedding
- Official Commands: `cocoindex update main` + `python main.py`
- Debugging: `cocoindex server -ci main`

---

## 🔄 **NEXT ACTIONS**
1. Enable PGVector extension in PostgreSQL
2. Create proper `main.py` following official example
3. Execute official CocoIndex pipeline
4. Verify vector embeddings created successfully

**REMEMBER: Follow the official methodology - the creators designed it correctly!**