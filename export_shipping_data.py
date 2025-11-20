#!/usr/bin/env python3
"""
Export structured shipping stem data from CocoIndex pipeline
Shows the actual JSON output from all 8 PDFs using the dataclass schema
"""

import os
from pathlib import Path
import cocoindex as ci
from psycopg_pool import ConnectionPool
import json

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

def export_structured_data():
    """Extract structured data through CocoIndex table name resolution"""

    # Get the actual table name CocoIndex created
    table_name = ci.utils.get_target_default_name(
        pdf_embedding_flow, "pdf_embeddings"
    )

    # Connect and export data
    pool = ConnectionPool(os.getenv("COCOINDEX_DATABASE_URL"))
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"""
                SELECT DISTINCT filename, structured_data
                FROM {table_name}
                WHERE structured_data IS NOT NULL
                ORDER BY filename
            """)

            results = cursor.fetchall()

            print(f"Documents processed: {len(results)}")
            print("=" * 60)

            # Save to file
            output_data = {}
            for filename, structured_data in results:
                print(f"\n=== {filename} ===")
                print(structured_data)
                print()

                # Add to output data structure
                if isinstance(structured_data, str):
                    try:
                        output_data[filename] = json.loads(structured_data)
                    except:
                        output_data[filename] = structured_data
                else:
                    output_data[filename] = structured_data

            # Write to JSON file
            with open('all_shipping_stem_data.json', 'w') as f:
                json.dump(output_data, f, indent=2)

            print(f"\n✅ Data exported to: all_shipping_stem_data.json")
            print(f"📊 Total documents: {len(results)}")

            # Count total entries
            total_entries = 0
            for filename, data in output_data.items():
                if isinstance(data, dict) and 'total_entries' in data:
                    total_entries += data['total_entries']
            print(f"📋 Total shipping entries: {total_entries}")

if __name__ == "__main__":
    from main import pdf_embedding_flow
    export_structured_data()