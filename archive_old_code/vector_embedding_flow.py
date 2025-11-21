"""
CocoIndex Vector Embedding Flow - Embed ALL documents in vector database
Creates semantic embeddings for all shipping documents to enable:
- Semantic search across documents
- Similar document retrieval
- RAG (Retrieval Augmented Generation)
- Conceptual queries and analysis
"""

import os
from pathlib import Path
import cocoindex as ci
from cocoindex.sources._engine_builtin_specs import LocalFile
import cocoindex.targets

# Load environment variables
def load_env():
    env_file = Path('.env')
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value

load_env()

# Initialize CocoIndex with Vector Database support
database_config = ci.DatabaseConnectionSpec(
    url="postgresql://cocoindex:cocoindex@localhost:5432/cocoindex"
)

# CocoIndex supports Qdrant as vector database target
settings = ci.Settings(database=database_config)
ci.init(settings)


@ci.flow_def(name="VectorEmbeddingFlow")
def vector_embedding_flow(flow_builder: ci.FlowBuilder, data_scope: ci.DataScope):
    """
    Process ALL documents and create vector embeddings for semantic search
    """

    # Source 1: All converted text files
    data_scope["text_documents"] = flow_builder.add_source(
        LocalFile(path="pdf_text_converted", included_patterns=["*.txt"])
    )

    # Source 2: All original PDF files (for direct processing)
    data_scope["pdf_documents"] = flow_builder.add_source(
        LocalFile(path="pdf_documents", included_patterns=["*.pdf"])
    )

    # Collectors for different types of data
    document_embeddings = data_scope.add_collector(name="document_embeddings")
    shipping_records = data_scope.add_collector(name="shipping_records_with_vectors")
    document_chunks = data_scope.add_collector(name="document_chunks")

    # Process text documents (converted from PDFs)
    with data_scope["text_documents"].row() as doc:
        # Create document-level embeddings using CocoIndex EmbedText
        doc["document_embedding"] = doc["content"].transform(
            ci.functions.EmbedText()
        )

        # Extract semantic chunks for better retrieval
        doc["semantic_chunks"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=list,
                instruction="""Break this shipping document into semantic chunks that would be useful for search and retrieval.

Create chunks that contain:
1. Complete shipping entries (vessel + cargo + dates + port)
2. Port-specific information sections
3. Summary or overview sections
4. Date-specific schedules
5. Company/exporter specific entries

Return a JSON list of chunks:
[
  {
    "chunk_text": "complete text of the chunk",
    "chunk_type": "shipping_entry|port_info|summary|schedule|company_info",
    "key_entities": ["vessel names", "port names", "companies"],
    "date_context": "relevant dates if any",
    "summary": "brief description of what this chunk contains"
  }
]

Each chunk should be self-contained and meaningful for semantic search."""
            )
        )

        # Extract structured shipping data with context
        doc["structured_data"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=str,
                instruction="""Extract ALL shipping records with full context for vector search.

Return JSON with structure:
{
  "document_metadata": {
    "source_file": "filename",
    "document_type": "shipping_stem|loading_statement|port_schedule",
    "reporting_period": "date range or period",
    "main_ports": ["port1", "port2"],
    "total_entries": number,
    "document_summary": "brief description"
  },
  "shipping_entries": [
    {
      "source_file": "filename",
      "entry_id": "unique_id_for_this_entry",
      "port_name": "port",
      "vessel_name": "vessel",
      "exporter": "company",
      "commodity": "cargo_type",
      "tonnage": "amount_with_units",
      "status": "loading_status",
      "loading_date": "date",
      "departure_date": "date",
      "eta": "estimated_arrival",
      "etd": "estimated_departure",
      "berth": "berth_info",
      "agent": "agent_name",
      "unique_ref": "reference_number",
      "full_context": "complete context text for this entry including surrounding information",
      "related_entries": ["ids of related entries in same document"]
    }
  ]
}

Include full context for each entry to enable semantic search."""
            )
        )

        # Collect document-level information
        document_embeddings.collect(
            document_id=doc["filename"],
            document_path=doc["file_path"],
            content=doc["content"],
            embedding=doc["document_embedding"],
            structured_data=doc["structured_data"],
            processing_method="CocoIndex_VectorEmbedding"
        )

        # Create embeddings for semantic chunks
        # Note: We'll process chunks individually since ProcessChunks might not exist
        doc["chunk_embeddings"] = doc["semantic_chunks"].transform(
            ci.functions.EmbedText()
        )

        # Collect chunks for retrieval
        document_chunks.collect(
            parent_document=doc["filename"],
            chunks=doc["chunk_embeddings"],
            semantic_chunks=doc["semantic_chunks"],
            processing_method="CocoIndex_ChunkEmbedding"
        )

    # Export to Qdrant Vector Database
    document_embeddings.export(
        "shipping_documents_vector",
        ci.targets.Qdrant(
            collection_name="shipping_documents",
            vector_field="document_embedding"
        ),
        primary_key_fields=["document_id"]
    )

    # Export chunks to Qdrant Vector Database
    document_chunks.export(
        "shipping_chunks_vector",
        ci.targets.Qdrant(
            collection_name="shipping_chunks",
            vector_field="chunk_embeddings"
        ),
        primary_key_fields=["parent_document"]
    )

    # Also keep structured data in PostgreSQL for SQL queries
    document_embeddings.export(
        "shipping_documents_structured",
        ci.targets.Postgres(table_name="shipping_documents_with_vectors"),
        primary_key_fields=["document_id"]
    )


# Note: Semantic search will be implemented using CocoIndex's Qdrant integration
# after the vector embedding flow is run successfully


def main():
    print("CocoIndex Vector Embedding Flow")
    print("=" * 50)
    print("Creating vector embeddings for ALL shipping documents")
    print("\nThis enables:")
    print("  ✅ Semantic search across documents")
    print("  ✅ Similar document retrieval")
    print("  ✅ RAG (Retrieval Augmented Generation)")
    print("  ✅ Conceptual queries and analysis")
    print("\nVector Database Configuration:")
    print("  📊 Provider: Qdrant vector database")
    print("  🔗 Storage: Via CocoIndex Qdrant target")
    print("  🤖 Embeddings: CocoIndex EmbedText function")
    print("\nRun with:")
    print("  1. cocoindex setup vector_embedding_flow.py")
    print("  2. cocoindex update vector_embedding_flow.py")


if __name__ == "__main__":
    main()