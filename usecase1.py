#!/usr/bin/env python3
"""
Use Case 1: Complete ETL Pipeline for Document Extraction

Pipeline: prepare() -> fetch() -> transform() -> save()
Each function enriches the context dict (ctx) and passes it forward.
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

from document_extraction_service import extract_structured_data_service, ExtractionConfig


def prepare() -> Dict[str, Any]:
    """
    Prepare function - populate context with schema and PDF paths

    Returns:
        ctx: Context dict with schema and paths
    """
    print("🔧 PREPARE: Setting up extraction context")

    # Document-centric extraction schema - extracts all relevant shipping data from each document
    schema = [
        {
            "schema_name": "shipping_data",
            "fields": [
                {"VESSEL_NAME": "str"},
                {"PORT_NAME": "str"},
                {"COMMODITY": "str"},
                {"TONNAGE": "str"},
                {"ETA": "str"},
                {"ETD": "str"},
                {"EXPORTER": "str"},
                {"AGENT": "str"},
                {"LOADING_STATUS": "str"},
                {"BERTH": "str"},
                {"REFERENCE_NUMBER": "str"},
                {"NOMINATION_DATE": "str"},
                {"LOADING_COMPLETION_DATE": "str"}
            ],
            "instruction": "Extract ALL shipping operations from this document. Include vessel names, port names, commodity types, tonnage, ETA, ETD, exporters, agents, loading status, berths, reference numbers, nomination dates, and loading completion dates for every vessel operation found."
        }
    ]

    # Use original PDF files for spatial-aware extraction testing
    pdf_paths = [
        "/Volumes/WD Green/dev/git/cocoindex/pdf_files/2857439.pdf",
        "/Volumes/WD Green/dev/git/cocoindex/pdf_files/Bunge_loadingstatement_2025-09-25.pdf",
        "/Volumes/WD Green/dev/git/cocoindex/pdf_files/CBH Shipping Stem 26092025.pdf",
        "/Volumes/WD Green/dev/git/cocoindex/pdf_files/document (1).pdf"
    ]

    # Filter to only existing files
    existing_paths = [path for path in pdf_paths if Path(path).exists()]

    ctx = {
        'schema': schema,
        'paths': existing_paths,
        'timestamp': datetime.now().isoformat(),
        'document_type': 'shipping_manifest'
    }

    print(f"   ✅ Schema: {len(schema)} extraction schema defined (document-centric shipping data)")
    print(f"   ✅ Paths: {len(existing_paths)} PDF files found")
    print(f"   ✅ Context initialized")

    return ctx


def fetch(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fetch function - load PDFs into memory from paths

    Args:
        ctx: Context dict with paths

    Returns:
        ctx: Enriched context with pdf_files in memory
    """
    print("\n📥 FETCH: Loading PDFs into memory")

    pdf_files = []
    loaded_files = []

    for path in ctx['paths']:
        try:
            # Read PDF files as binary data
            with open(path, 'rb') as f:
                pdf_bytes = f.read()
                pdf_files.append(pdf_bytes)
                loaded_files.append(Path(path).name)
                print(f"   ✅ Loaded: {Path(path).name} ({len(pdf_bytes)} bytes)")

        except Exception as e:
            print(f"   ❌ Failed to load {path}: {e}")

    # Enrich context
    ctx['pdf_files'] = pdf_files
    ctx['loaded_files'] = loaded_files
    ctx['files_loaded'] = len(pdf_files)

    print(f"   📊 Total files loaded: {len(pdf_files)}")

    return ctx


def transform(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform function - run extraction service pipeline

    Args:
        ctx: Context dict with schema and pdf_files

    Returns:
        ctx: Enriched context with output results
    """
    print("\n🔄 TRANSFORM: Running extraction pipeline")

    # Configure extraction
    extraction_config = ExtractionConfig(
        models=[
            {"name": "gpt-4o", "retries": 2, "timeout": 60},
            {"name": "gpt-3.5-turbo", "retries": 1, "timeout": 45}
        ]
    )

    print(f"   🎯 Processing {ctx['files_loaded']} files with {len(ctx['schema'])} schema (document-centric approach)")

    try:
        # Run the extraction service
        output = extract_structured_data_service(
            pdf_files=ctx['pdf_files'],
            data_schemas=ctx['schema'],
            document_type=ctx['document_type'],
            extraction_config=extraction_config,
            filenames=ctx['loaded_files']
        )

        # Enrich context
        ctx['output'] = output
        ctx['extraction_success'] = True

        # Log summary for document-based structure
        documents = output.get('documents', [])
        total_docs = len(documents)
        print(f"   ✅ Extraction completed successfully")
        print(f"   📊 Total documents processed: {total_docs}")

        # Count successful extractions for document-centric approach
        successful_docs = 0
        for doc in documents:
            # Check if document has meaningful extraction data and no errors
            has_data = False
            for schema_config in ctx['schema']:
                schema_key = schema_config['schema_name']
                if (schema_key in doc and
                    doc[schema_key] and
                    len(str(doc[schema_key])) > 10):  # Basic check for meaningful content
                    has_data = True
                    break

            if has_data and 'error' not in doc.get('document_metadata', {}):
                successful_docs += 1

        print(f"   📋 Shipping data extraction: {successful_docs}/{total_docs} documents processed successfully")

        # Show breakdown by document
        for i, doc in enumerate(documents[:3], 1):  # Show first 3 for brevity
            filename = doc.get('document_metadata', {}).get('filename', f'Document {i}')
            if isinstance(filename, dict):
                filename = filename.get('filename', f'Document {i}')
            status = "✅ Success" if any(doc.get(s['schema_name']) for s in ctx['schema']) else "❌ Failed"
            print(f"      📄 {filename}: {status}")

    except Exception as e:
        print(f"   ❌ Extraction failed: {e}")
        ctx['output'] = {"error": str(e)}
        ctx['extraction_success'] = False

    return ctx


def save(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """
    Save function - write results to JSON file

    Args:
        ctx: Context dict with output

    Returns:
        ctx: Enriched context with save information
    """
    print("\n💾 SAVE: Writing results to JSON file")

    # Generate output filename
    timestamp = ctx['timestamp'].replace(':', '-').replace('.', '-')
    output_filename = f"extraction_results_{timestamp}.json"
    output_path = Path(output_filename)

    try:
        # Prepare complete results
        complete_output = {
            'metadata': {
                'processing_timestamp': ctx['timestamp'],
                'document_type': ctx['document_type'],
                'files_processed': ctx.get('files_loaded', 0),
                'extraction_success': ctx.get('extraction_success', False),
                'loaded_files': ctx.get('loaded_files', [])
            },
            'results': ctx['output']
        }

        # Write to JSON file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(complete_output, f, indent=2, ensure_ascii=False)

        # Enrich context
        ctx['output_file'] = str(output_path.absolute())
        ctx['file_size'] = output_path.stat().st_size

        print(f"   ✅ Results saved to: {output_path}")
        print(f"   📊 File size: {ctx['file_size']:,} bytes")

    except Exception as e:
        print(f"   ❌ Failed to save results: {e}")
        ctx['save_error'] = str(e)

    return ctx


def run_pipeline():
    """
    Run the complete ETL pipeline: prepare -> fetch -> transform -> save
    """
    print("🚀 Starting Document Extraction ETL Pipeline")
    print("=" * 60)

    # ETL Pipeline
    try:
        ctx = prepare()
        ctx = fetch(ctx)
        ctx = transform(ctx)
        ctx = save(ctx)

        print("\n" + "=" * 60)
        print("✅ ETL Pipeline completed successfully!")
        print(f"📄 Output file: {ctx.get('output_file', 'Not saved')}")

        return ctx

    except Exception as e:
        print(f"\n❌ Pipeline failed: {e}")
        return {"pipeline_error": str(e)}


if __name__ == "__main__":
    final_ctx = run_pipeline()