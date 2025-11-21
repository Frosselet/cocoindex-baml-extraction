"""
New usecase1.py using the step function architecture.
This replaces the old monolithic approach with the modular pipeline.
"""
import sys
import time
from pathlib import Path

# Add src to Python path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.pipeline.document_pipeline import process_multiple_documents
from src.utils import setup_pipeline_logging, create_output_path, save_json_safely

def main():
    """Main function using the new step function architecture."""

    # Setup logging
    logger = setup_pipeline_logging("INFO", "logs/pipeline.log")
    logger.info("Starting document processing with new step function architecture")

    # Define input files (using organized inputs directory)
    pdf_files = [
        "/Volumes/WD Green/dev/git/cocoindex/inputs/CBH Shipping Stem 26092025.pdf",
        "/Volumes/WD Green/dev/git/cocoindex/inputs/Shipping-Stem-2025-09-30.pdf",
        "/Volumes/WD Green/dev/git/cocoindex/inputs/shipping-stem-2025-11-13.pdf"
    ]

    # Verify files exist
    existing_files = []
    for pdf_file in pdf_files:
        if Path(pdf_file).exists():
            existing_files.append(pdf_file)
            logger.info(f"Found input file: {pdf_file}")
        else:
            logger.warning(f"File not found: {pdf_file}")

    if not existing_files:
        logger.error("No input files found. Exiting.")
        return

    logger.info(f"Processing {len(existing_files)} PDF files using step function pipeline")

    # Process documents using the new pipeline
    start_time = time.time()

    try:
        # Process all documents
        results = process_multiple_documents(existing_files, "usecase1")

        processing_time = time.time() - start_time
        logger.info(f"Pipeline processing completed in {processing_time:.2f} seconds")

        # Save individual results and compile summary
        summary = {
            "processing_summary": {
                "total_files": len(existing_files),
                "processing_time_seconds": round(processing_time, 2),
                "architecture": "step_function_pipeline"
            },
            "results": []
        }

        output_dir = "outputs/step_function_results"

        for i, result in enumerate(results):
            # Save individual result
            output_file = create_output_path(
                existing_files[i],
                output_dir,
                "step_result"
            )

            if save_json_safely(result, output_file):
                logger.info(f"Saved result: {output_file}")
            else:
                logger.error(f"Failed to save result: {output_file}")

            # Add to summary
            summary["results"].append({
                "file": existing_files[i],
                "status": result.get("processing_status", "unknown"),
                "entries_extracted": result.get("entries_extracted", 0),
                "flow_id": result.get("flow_id", "unknown"),
                "output_file": output_file
            })

        # Save summary
        summary_file = create_output_path("summary", output_dir, "step_pipeline", ".json")
        if save_json_safely(summary, summary_file):
            logger.info(f"Processing summary saved: {summary_file}")

        # Print results summary
        print("\n" + "="*80)
        print("STEP FUNCTION PIPELINE PROCESSING RESULTS")
        print("="*80)
        print(f"Total files processed: {summary['processing_summary']['total_files']}")
        print(f"Total processing time: {summary['processing_summary']['processing_time_seconds']} seconds")
        print(f"Architecture: {summary['processing_summary']['architecture']}")
        print("\nPer-file results:")
        print("-" * 80)

        total_entries = 0
        for result_summary in summary["results"]:
            filename = Path(result_summary["file"]).name
            status = result_summary["status"]
            entries = result_summary["entries_extracted"]
            flow_id = result_summary["flow_id"]

            print(f"File: {filename}")
            print(f"  Status: {status}")
            print(f"  Entries extracted: {entries}")
            print(f"  Flow ID: {flow_id}")
            print(f"  Output: {result_summary['output_file']}")
            print()

            total_entries += entries

        print("-" * 80)
        print(f"TOTAL ENTRIES EXTRACTED: {total_entries}")
        print("="*80)

        # Final validation
        success_count = sum(1 for r in summary["results"] if r["status"] == "success")
        if success_count == 0:
            logger.error("NO SUCCESSFUL EXTRACTIONS - PIPELINE NEEDS INVESTIGATION")
            print("\n⚠️  WARNING: No documents were successfully processed!")
            print("   This indicates the new pipeline architecture may have issues.")
        elif success_count < len(existing_files):
            logger.warning(f"PARTIAL SUCCESS - {success_count}/{len(existing_files)} files processed")
            print(f"\n⚠️  PARTIAL SUCCESS: {success_count}/{len(existing_files)} files processed successfully")
        else:
            logger.info("ALL FILES PROCESSED SUCCESSFULLY")
            print("\n✅ SUCCESS: All files processed successfully with step function architecture")

    except Exception as e:
        logger.error(f"Pipeline processing failed: {e}")
        print(f"\n❌ PIPELINE FAILED: {e}")
        raise

if __name__ == "__main__":
    main()