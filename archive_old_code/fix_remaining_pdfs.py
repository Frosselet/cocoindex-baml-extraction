"""
Debug and fix extraction for the 2 PDFs that returned empty results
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


@ci.flow_def(name="FixRemainingPdfs")
def fix_remaining_pdfs_flow(flow_builder: ci.FlowBuilder, data_scope: ci.DataScope):
    """
    Debug extraction for the 2 PDFs with more detailed prompts
    """

    # Source: The 2 remaining PDFs
    data_scope["remaining_pdfs"] = flow_builder.add_source(
        LocalFile(path="pdf_documents", included_patterns=["2857439.pdf", "document (1).pdf"])
    )

    # Collector for extracted shipping data
    shipping_records = data_scope.add_collector(name="fixed_pdf_records")

    # Process each remaining PDF with more detailed extraction
    with data_scope["remaining_pdfs"].row() as doc:
        # Extract all shipping records with more specific prompts
        doc["normalized_records"] = doc["content"].transform(
            ci.functions.ExtractByLlm(
                llm_spec=ci.LlmSpec(
                    api_type=ci.LlmApiType.OPENAI,
                    model="gpt-4o"
                ),
                output_type=str,
                instruction="""You are extracting shipping data from a PDF document. Look carefully for ANY table, list, or structured data containing ship information.

Look for these patterns:
- Ship/vessel names (often in ALL CAPS or mixed case)
- Port names (cities, terminals, berths)
- Cargo/commodity types (wheat, grain, coal, etc.)
- Tonnage amounts (numbers with tonnes, MT, t)
- Dates (loading, departure, ETA, ETD)
- Company names (exporters, agents)
- Reference numbers or slot IDs
- Status information (loading, departed, etc.)

Extract EVERY entry you can find, even if some fields are missing.

Return JSON in this EXACT format:
{
  "table_data": [
    {
      "source_file": "filename.pdf",
      "port_name": "port or terminal name",
      "vessel_name": "ship or vessel name",
      "exporter": "company name",
      "commodity": "cargo type",
      "tonnage": "amount with units",
      "status": "loading status or condition",
      "loading_date": "loading or arrival date",
      "departure_date": "departure or ETD date",
      "eta": "estimated arrival",
      "etd": "estimated departure",
      "berth": "berth or terminal info",
      "agent": "agent or operator name",
      "unique_ref": "reference or slot number"
    }
  ]
}

If you find ANY shipping-related information at all, extract it. If truly no shipping data exists, return {"table_data": []}."""
            )
        )

        # Collect the normalized records
        shipping_records.collect(
            document_filename=doc["filename"],
            extracted_table_data=doc["normalized_records"],
            processing_method="CocoIndex_FixedExtraction"
        )

    # Export to separate table
    shipping_records.export(
        "fixed_pdf_shipping_table",
        ci.targets.Postgres(table_name="fixed_pdf_shipping_table"),
        primary_key_fields=["document_filename"]
    )


def main():
    print("CocoIndex Fixed PDF Extraction")
    print("=" * 50)
    print("Re-processing 2857439.pdf and document (1).pdf with improved prompts")
    print("\nRun with:")
    print("  1. cocoindex setup fix_remaining_pdfs.py")
    print("  2. cocoindex update fix_remaining_pdfs.py")


if __name__ == "__main__":
    main()