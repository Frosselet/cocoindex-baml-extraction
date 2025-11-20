"""
Simple Vector Embedding Flow - Store embeddings in PostgreSQL
Creates document embeddings alongside structured data in PostgreSQL
Works immediately without requiring external vector database setup.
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

# Initialize CocoIndex
database_config = ci.DatabaseConnectionSpec(
    url="postgresql://cocoindex:cocoindex@localhost:5432/cocoindex"
)
settings = ci.Settings(database=database_config)
ci.init(settings)


@ci.flow_def(name="SimpleVectorEmbedding")
def simple_vector_embedding_flow(flow_builder: ci.FlowBuilder, data_scope: ci.DataScope):
    """
    Create embeddings for all documents and store in PostgreSQL
    """

    # Source: All converted text files
    data_scope["text_documents"] = flow_builder.add_source(
        LocalFile(path="pdf_text_converted", included_patterns=["*.txt"])
    )

    # Collector for documents with embeddings
    document_embeddings = data_scope.add_collector(name="documents_with_embeddings")

    # Process text documents
    with data_scope["text_documents"].row() as doc:
        # Create document-level embeddings
        doc["document_embedding"] = doc["content"].transform(
            ci.functions.EmbedText()
        )

        # Extract structured shipping data (same as other flows)
        doc["structured_data"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=str,
                instruction="""Extract ALL shipping records with context for search.

Return JSON with structure:
{
  "document_metadata": {
    "source_file": "filename",
    "document_type": "shipping_stem|loading_statement|port_schedule",
    "reporting_period": "date range",
    "main_ports": ["port1", "port2"],
    "total_entries": number,
    "document_summary": "brief description"
  },
  "shipping_entries": [
    {
      "source_file": "filename",
      "entry_id": "unique_id",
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
      "search_context": "searchable text summary of this entry"
    }
  ]
}

Include search_context for each entry."""
            )
        )

        # Create summary for search
        doc["search_summary"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=str,
                instruction="""Create a comprehensive search summary of this shipping document.

Include:
- Main ports mentioned
- Vessel names and shipping lines
- Cargo types and commodities
- Date ranges covered
- Key companies and exporters
- Notable quantities or special operations

Return as plain text optimized for search and retrieval."""
            )
        )

        # Collect all data including embeddings
        document_embeddings.collect(
            document_id=doc["filename"],
            document_path=doc["file_path"],
            content=doc["content"],
            document_embedding=doc["document_embedding"],
            structured_data=doc["structured_data"],
            search_summary=doc["search_summary"],
            processing_method="SimpleVectorEmbedding"
        )

    # Export to PostgreSQL with embeddings
    document_embeddings.export(
        "shipping_documents_with_embeddings",
        ci.targets.Postgres(table_name="shipping_documents_with_embeddings"),
        primary_key_fields=["document_id"]
    )


def main():
    print("Simple Vector Embedding Flow")
    print("=" * 50)
    print("Creating embeddings for ALL shipping documents")
    print("Storing in PostgreSQL alongside structured data")
    print("")
    print("✅ No external vector database required")
    print("✅ Embeddings stored in PostgreSQL")
    print("✅ Works with existing CocoIndex setup")
    print("✅ Enables similarity search via PostgreSQL")
    print("")
    print("Run with:")
    print("  1. cocoindex setup simple_vector_embedding.py")
    print("  2. cocoindex update simple_vector_embedding.py")


if __name__ == "__main__":
    main()