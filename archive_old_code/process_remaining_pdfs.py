"""
CocoIndex flow to process the 2 remaining PDFs that can be handled directly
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


@ci.flow_def(name="RemainingPdfExtraction")
def remaining_pdf_extraction_flow(flow_builder: ci.FlowBuilder, data_scope: ci.DataScope):
    """
    Process the 2 remaining PDFs that CocoIndex can handle directly
    """

    # Source: The 2 remaining PDFs that weren't converted
    data_scope["remaining_pdfs"] = flow_builder.add_source(
        LocalFile(path="pdf_documents", included_patterns=["2857439.pdf", "document (1).pdf"])
    )

    # Collector for extracted shipping data
    shipping_records = data_scope.add_collector(name="remaining_pdf_records")

    # Process each remaining PDF
    with data_scope["remaining_pdfs"].row() as doc:
        # Extract all shipping records as normalized table data
        doc["normalized_records"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=str,
                instruction="""Extract ALL shipping records from this PDF into flat table format.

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
- Put actual original PDF filename in source_file
- Use empty string "" for missing data
- Return empty array if no shipping data found"""
            )
        )

        # Collect the normalized records
        shipping_records.collect(
            document_filename=doc["filename"],
            extracted_table_data=doc["normalized_records"],
            processing_method="CocoIndex_DirectPDF"
        )

    # Export to separate table for remaining PDFs
    shipping_records.export(
        "remaining_pdf_shipping_table",
        ci.targets.Postgres(table_name="remaining_pdf_shipping_table"),
        primary_key_fields=["document_filename"]
    )


def main():
    print("CocoIndex Remaining PDF Extraction")
    print("=" * 50)
    print("Processing the 2 remaining PDFs directly with CocoIndex")
    print("\nPDFs to process:")
    print("  • 2857439.pdf")
    print("  • document (1).pdf")
    print("\nRun with:")
    print("  1. cocoindex setup process_remaining_pdfs.py")
    print("  2. cocoindex update process_remaining_pdfs.py")


if __name__ == "__main__":
    main()