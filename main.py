import cocoindex
import os
from dotenv import load_dotenv
from psycopg_pool import ConnectionPool
from jinja2 import Template
import openai
import json
from shipping_schemas import ShippingStemDocument, ShippingStemEntry


@cocoindex.flow_def(name="PdfEmbedding")
def pdf_embedding_flow(
    flow_builder: cocoindex.FlowBuilder, data_scope: cocoindex.DataScope
):
    """CocoIndex flow that processes text files and creates embeddings in PostgreSQL."""
    # Use our preprocessed text files
    data_scope["documents"] = flow_builder.add_source(
        cocoindex.sources.LocalFile(path="pdf_text_converted", included_patterns=["*.txt"])
    )

    pdf_embeddings = data_scope.add_collector()

    with data_scope["documents"].row() as doc:
        # Chunk the text using CocoIndex
        doc["chunks"] = doc["content"].transform(
            cocoindex.functions.SplitRecursively(),
            language="markdown",
            chunk_size=2000,
            chunk_overlap=500,
        )

        # Extract structured shipping stem data using CocoIndex LLM with dataclass schema
        doc["structured_data"] = doc["content"].transform(
            cocoindex.functions.ExtractByLlm(
                llm_spec=cocoindex.LlmSpec(
                    api_type=cocoindex.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=ShippingStemDocument,
                instruction="Extract ALL vessel operations from this shipping stem document. Include vessel names, port names, commodity types, tonnage, ETA, ETD, exporters, agents, loading status, berths, and reference numbers for every stem entry found."
            )
        )

        with doc["chunks"].row() as chunk:
            # Create embeddings using CocoIndex with OpenAI
            chunk["embedding"] = chunk["text"].transform(
                cocoindex.functions.EmbedText(
                    api_type=cocoindex.LlmApiType.OPENAI,
                    model="text-embedding-ada-002"  # More stable model
                )
            )

            pdf_embeddings.collect(
                id=cocoindex.GeneratedField.UUID,
                filename=doc["filename"],
                location=chunk["location"],
                text=chunk["text"],
                embedding=chunk["embedding"],
                structured_data=doc["structured_data"]
            )

    # Export to PostgreSQL with vector indexing
    pdf_embeddings.export(
        "pdf_embeddings",
        cocoindex.targets.Postgres(),
        primary_key_fields=["id"],
        vector_indexes=[
            cocoindex.VectorIndexDef(
                field_name="embedding",
                metric=cocoindex.VectorSimilarityMetric.COSINE_SIMILARITY,
            )
        ],
    )


def search_embeddings(query: str, top_k: int = 5):
    """Search using OpenAI embeddings and PostgreSQL"""
    client = openai.OpenAI()

    # Create query embedding
    response = client.embeddings.create(
        input=query,
        model="text-embedding-3-small"
    )
    query_vector = response.data[0].embedding

    # Search in PostgreSQL
    pool = ConnectionPool(os.getenv("COCOINDEX_DATABASE_URL"))
    with pool.connection() as conn:
        with conn.cursor() as cur:
            # Get table name from CocoIndex
            table_name = cocoindex.utils.get_target_default_name(
                pdf_embedding_flow, "pdf_embeddings"
            )

            cur.execute(f"""
                SELECT filename, text, structured_data,
                       embedding <=> %s::vector AS distance
                FROM {table_name}
                ORDER BY distance LIMIT %s
            """, (json.dumps(query_vector), top_k))

            results = []
            for row in cur.fetchall():
                results.append({
                    "filename": row[0],
                    "text": row[1][:200] + "...",
                    "structured_data": row[2],
                    "score": 1.0 - row[3]
                })
            return results


SEARCH_TEMPLATE = Template("""
🔍 Search Results for: "{{ query }}"
{% for result in results %}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📄 {{ result.filename }} | Score: {{ "%.3f"|format(result.score) }}
📝 {{ result.text }}
{% if result.structured_data %}
🚢 Structured Data: {{ result.structured_data[:100] }}...
{% endif %}
{% endfor %}
""")


def _main():
    """Interactive search interface"""
    print("🥥 CocoIndex PDF Vector Search")
    print("=" * 60)
    print("✅ PostgreSQL + PGVector enabled")
    print("📄 8 PDF files preprocessed and ready")
    print("🤖 Using OpenAI embeddings + CocoIndex data flows")
    print("💡 Example: 'wheat shipments', 'Bunge operations', 'Port Kembla'")
    print()

    while True:
        query = input("Search query (Enter to quit): ")
        if query == "":
            break

        try:
            results = search_embeddings(query)
            if results:
                print(SEARCH_TEMPLATE.render(query=query, results=results))
            else:
                print("No results found. Make sure embeddings are created with 'cocoindex update main'")
        except Exception as e:
            print(f"❌ Search error: {e}")


if __name__ == "__main__":
    load_dotenv()
    cocoindex.init()
    _main()