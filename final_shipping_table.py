"""
Final CocoIndex flow: ALL shipping records from ALL sources in ONE normalized table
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


@ci.flow_def(name="FinalShippingTable")
def final_shipping_table_flow(flow_builder: ci.FlowBuilder, data_scope: ci.DataScope):
    """
    Process ALL files and extract ALL shipping records into ONE table
    """

    # Single source: ALL converted text files (Microsoft PDFs converted to text)
    data_scope["all_documents"] = flow_builder.add_source(
        LocalFile(path="pdf_text_converted", included_patterns=["*.txt"])
    )

    # Single collector for ALL shipping records
    shipping_records = data_scope.add_collector(name="shipping_records")

    # Process each document
    with data_scope["all_documents"].row() as doc:
        # Extract all shipping records as normalized table data
        doc["normalized_records"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=str,
                instruction="""Extract ALL shipping records from this document into flat table format.

Return JSON with ALL records in this exact structure:
{
  "table_data": [
    {
      "source_file": "original_pdf_filename",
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
      "unique_ref": "reference_number"
    }
  ]
}

IMPORTANT:
- Extract EVERY shipping entry from ALL tables/sections
- Use consistent field names exactly as shown
- Put actual original PDF filename in source_file (not .txt filename)
- Use empty string "" for missing data
- Return empty array if no shipping data found"""
            )
        )

        # Collect the normalized records
        shipping_records.collect(
            document_filename=doc["filename"],
            extracted_table_data=doc["normalized_records"],
            processing_method="CocoIndex_ExtractByLlm"
        )

    # Export to single normalized table
    shipping_records.export(
        "final_shipping_table",
        ci.targets.Postgres(table_name="final_shipping_table"),
        primary_key_fields=["document_filename"]
    )


def main():
    print("CocoIndex Final Shipping Table Generation")
    print("=" * 50)
    print("Creating ONE normalized table with ALL shipping records")
    print("\nRun with:")
    print("  1. cocoindex setup final_shipping_table.py")
    print("  2. cocoindex update final_shipping_table.py")


if __name__ == "__main__":
    main()