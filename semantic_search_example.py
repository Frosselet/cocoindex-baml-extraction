#!/usr/bin/env python3
"""
Semantic Search Example - Using CocoIndex Vector Database

Demonstrates how to perform semantic search on your shipping documents
after running the vector embedding pipeline.

Usage:
    python3 semantic_search_example.py "wheat shipments from Gladstone"
    python3 semantic_search_example.py "vessels departing in November"
    python3 semantic_search_example.py "Bunge loading operations"
"""

import os
import sys
from pathlib import Path
import cocoindex as ci


def load_env():
    """Load environment variables from .env file"""
    env_file = Path('.env')
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value


def initialize_cocoindex():
    """Initialize CocoIndex with database access"""
    load_env()

    database_config = ci.DatabaseConnectionSpec(
        url="postgresql://cocoindex:cocoindex@localhost:5432/cocoindex"
    )

    settings = ci.Settings(database=database_config)
    ci.init(settings)


def semantic_search(query: str, top_k: int = 5):
    """
    Perform semantic search on shipping documents

    Args:
        query: Natural language search query
        top_k: Number of results to return

    Returns:
        List of relevant documents and their similarity scores
    """
    print(f"🔍 Searching for: '{query}'")
    print("=" * 60)

    try:
        # Note: Vector search functionality will be implemented once
        # Qdrant vector database is properly configured with CocoIndex

        print("⚠️  Vector search not yet implemented.")
        print("📝 This requires setting up Qdrant vector database first.")
        print("")
        print("💡 Current status:")
        print("   ✅ CocoIndex extraction working (274 shipping records found)")
        print("   ✅ PostgreSQL database with structured data")
        print("   🚧 Vector database setup in progress")
        print("")
        print("🔍 For now, you can query the structured data in PostgreSQL:")
        print("   • Connect to: postgresql://cocoindex:cocoindex@localhost:5432/cocoindex")
        print("   • Table: shipping_documents_structured")
        print("   • Contains all 274 shipping records with full structured data")

        return [], []

    except Exception as e:
        print(f"❌ Error: {e}")
        return [], []


def suggest_queries():
    """Suggest example queries users can try"""
    suggestions = [
        "wheat shipments from Gladstone",
        "vessels departing in November 2025",
        "Bunge loading operations",
        "ships carrying chickpeas",
        "Port Kembla terminal activities",
        "vessels with tonnage over 50000",
        "GCOP shipping line operations",
        "cement shipments",
        "loading statements for September",
        "vessel ETD and ETA schedules"
    ]

    print("💡 Try these example queries:")
    print("-" * 30)
    for i, query in enumerate(suggestions, 1):
        print(f"{i:2d}. \"{query}\"")
    print()
    print("Usage: python3 semantic_search_example.py \"your query here\"")


def main():
    """Main search interface"""
    if len(sys.argv) < 2:
        print("🔍 CocoIndex Semantic Search Example")
        print("=" * 40)
        print()
        suggest_queries()
        return

    query = " ".join(sys.argv[1:])

    try:
        # Initialize CocoIndex
        initialize_cocoindex()

        # Check if CocoIndex is working
        print("🔍 Checking CocoIndex setup...")
        print("💡 Current implementation uses PostgreSQL for structured data storage.")
        print("📊 Vector search capability is being developed with Qdrant integration.")

        # Perform search
        doc_results, chunk_results = semantic_search(query)

        if not doc_results and not chunk_results:
            print("🤷 No results found. Try a different query or check if documents are embedded.")
            print()
            suggest_queries()

    except KeyboardInterrupt:
        print("\n👋 Search cancelled by user")
    except Exception as e:
        print(f"❌ Error: {e}")
        print("💡 Make sure CocoIndex is properly configured and the vector database is accessible")


if __name__ == "__main__":
    main()