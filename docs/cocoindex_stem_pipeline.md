# PDF-to-Knowledge-Graph Using CocoIndex — Discussion Transcript

## 1. Context

This document transcribes and structures the full discussion regarding:
- Using **cocoindex** to extract semantic information from PDFs
- Avoiding brittle table extraction techniques
- Building a **knowledge graph (KG)** from unstructured PDF content
- Producing a **unified tabular schema** from multiple heterogeneous documents
- Deploying the solution on **AWS Lambda (Docker)**
- Using semantic ET(K)L principles.

---

## 2. Key Problem

You have several PDF documents containing **port stem information**.  
Although the **schemas differ**, the **semantics are identical** (vessel, ETA, cargo, berth, port, operations…).

You **do not want to extract tables** using pdfplumber/camelot/tabula because:
- Table extractors are fragile.
- Output changes with formatting.
- Fails on merged cells and multi-line headers.
- Breaks when schema changes.

Instead, you want:
- **Cocoindex** to directly interpret the PDF text blocks
- Infer entities, relations, and latent schemas
- Build a **knowledge graph** first
- Then produce a unified, clean final table.

---

## 3. Why CocoIndex Is the Right Tool

Cocoindex can:
- Chunk unstructured PDF text
- Embed text semantically
- Cluster semantically similar items
- Infer entity types and attributes
- Connect them into a graph structure
- Allow a **latent schema to emerge** naturally
- Export a unified structure regardless of layout inconsistencies

This replaces the fragile:
```
PDF → table parser → dataframe
```
with the more robust:
```
PDF → text blocks → cocoindex semantic engine → knowledge graph → unified table
```

---

## 4. The Architecture (No Table Parsing)

### **Step 1: Extract text blocks (not tables)**  
Using **pymupdf** or **pdfminer.six**:

- Extract text chunks
- Keep coordinates (x, y), page, block grouping
- Do *not* attempt to parse rows/columns

Example chunk:
```
{"text": "Vessel: Athena", "x": 65, "y": 731}
{"text": "ETA: 15 JAN 2025", "x": 65, "y": 712}
{"text": "Cargo: Crude Oil 100KT", "x": 320, "y": 712}
{"text": "Berth: B2", "x": 540, "y": 712}
```

---

### **Step 2: Feed chunks into CocoIndex**

Each extracted block becomes a semantic item:

```python
chunk_id = cocoindex.add(text, metadata={x, y, page})
```

Cocoindex performs:
- semantic chunk embedding
- layout-aware adjacency interpretation
- pattern clustering
- type inference (ETA, vessel, cargo, etc.)
- cross-document semantic grouping

---

### **Step 3: CocoIndex builds the Knowledge Graph**

Cocoindex discovers repeating structures:

```
Vessel → StemEvent → (Cargo, ETA, Berth, Port)
```

Across documents, cocoindex groups:
- Ship names
- Dates
- Cargo quantites
- Ports
- Etc.

Result is a **latent semantic graph**:
```
[Vessel Athena] -> [StemEvent #455] -> [Cargo Crude Oil]
[Vessel Athena] -> ETA: 2025-01-15
[StemEvent #455] -> Berth: B2
```

---

### **Step 4: Define the Target Canonical Schema**

You define a stable target model:

```
StemEvent:
  vessel
  eta
  port
  cargo_type
  cargo_qty
  berth
```

Cocoindex maps inferred fields to this model using semantic similarity.

---

### **Step 5: Generate the Unified Table**

From the KG:

```python
rows = []
for stem in cocoindex.entities("StemEvent"):
    rows.append({
        "vessel": get(stem, "vessel"),
        "eta": get(stem, "eta"),
        "operation": get(stem, "operation"),
        "cargo_type": get(stem, "cargo_type"),
        "cargo_qty": get(stem, "cargo_qty"),
        "berth": get(stem, "berth"),
        "port": get(stem, "port"),
    })
```

Unified dataframe emerges:
| vessel | eta | cargo_type | cargo_qty | operation | berth | port |
|--------|---------|--------------|-----------|-----------|-------|--------|
| Athena | 2025-01-15 | Crude Oil | 100000 | Loading | B-2 | Singapore |
| … | … | … | … | … | … | … |

---

## 5. Why This Architecture Is Superior

### **Avoids PDF parsing failures**
- No dependency on lines, borders, OCR quirks, or merged cells
- Layout inconsistencies do not break the system

### **Semantic-first approach**
- Uses embeddings to infer meaning
- Automatically aligns synonyms:
  - "VSL" → vessel  
  - "Qty" → cargo_qty  
  - "Arrival" → eta  

### **Knowledge-graph based**
- Relations are preserved
- Structure emerges over time
- Scales across heterogeneous documents

### **ET(K)L compatible**
- Prepare → fetch → transform → save  
- BAML or Pydantic schema typing can be added
- Atlan observability metrics can be integrated

---

## 6. AWS Lambda (Docker) Compatibility

This pipeline *does work* in Lambda with a Docker image.

### What runs in Lambda:
- PDF text extraction  
- Cocoindex chunking  
- Cocoindex KG creation  
- Schema harmonization  
- Final unified table output  

### What should NOT run in Lambda:
- Heavy Qdrant server  
→ use Qdrant Cloud / ECS / Fargate if you need persistence

---

## 7. Final Summary

**This approach gives you:**
- Bulletproof semantic extraction from ugly PDFs  
- Cocoindex-built knowledge graph  
- Canonical, unified table output  
- Robust behavior even when schemas change  
- No dependency on brittle table extractors  
- Easy deployment in AWS Lambda Docker  

---

If you want, I can now produce a:
- Full code implementation  
- Docker-ready Lambda package  
- Architecture diagram  
- ET(K)L script with observability hooks  
- BAML-based type inference layer  

Just tell me.  
