#!/usr/bin/env python3
"""
Comprehensive test runner for document processing pipeline.

This script processes all PDFs in the inputs directory and saves results
in an organized test output folder structure.
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.pipeline.document_pipeline import DocumentProcessingPipeline
from src.models.types import ProcessingContext
def get_test_directory() -> Path:
    """Get or create the test output directory."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    test_dir = Path("outputs/test_runs") / f"{timestamp}_comprehensive_test"

    # Create subdirectories
    (test_dir / "json_results").mkdir(parents=True, exist_ok=True)
    (test_dir / "markdown_output").mkdir(parents=True, exist_ok=True)
    (test_dir / "logs").mkdir(parents=True, exist_ok=True)
    (test_dir / "sanitized_pdfs").mkdir(parents=True, exist_ok=True)

    return test_dir

def get_input_pdfs() -> List[Path]:
    """Get list of PDF files to process (excluding sanitized versions)."""
    inputs_dir = Path("inputs")
    if not inputs_dir.exists():
        raise ValueError("Inputs directory not found")

    # Get all PDF files, excluding sanitized versions
    pdf_files = []
    for pdf_file in inputs_dir.glob("*.pdf"):
        if not pdf_file.name.endswith("_sanitized.pdf"):
            pdf_files.append(pdf_file)

    return sorted(pdf_files)

def setup_test_logging(test_dir: Path) -> logging.Logger:
    """Set up logging for the test run."""
    log_file = test_dir / "logs" / "test_run.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)

    # Clear any existing handlers
    logging.getLogger().handlers = []

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )

    return logging.getLogger(__name__)

def process_single_pdf(pdf_path: Path, test_dir: Path, logger: logging.Logger) -> Dict[str, Any]:
    """Process a single PDF and save results."""
    logger.info(f"Processing: {pdf_path.name}")

    try:
        # Initialize pipeline
        pipeline = DocumentProcessingPipeline()

        # Process the PDF
        context = pipeline.process_document(pdf_path)

        if not context:
            logger.error(f"Failed to process {pdf_path.name}: No context returned")
            return {"status": "failed", "error": "No context returned"}

        # Save markdown output if available
        if context.markdown_content:
            markdown_file = test_dir / "markdown_output" / f"{pdf_path.stem}.md"
            with open(markdown_file, 'w', encoding='utf-8') as f:
                f.write(context.markdown_content)
            logger.info(f"Saved markdown: {markdown_file.name}")

        # Copy sanitized PDF if available
        if context.sanitized_pdf and context.sanitized_pdf.exists():
            import shutil
            sanitized_dest = test_dir / "sanitized_pdfs" / context.sanitized_pdf.name
            shutil.copy2(context.sanitized_pdf, sanitized_dest)
            logger.info(f"Saved sanitized PDF: {sanitized_dest.name}")

        # Serialize final results
        from src.steps.json_serialization import json_serialization_step
        result = json_serialization_step(context)

        # Save JSON result
        json_file = test_dir / "json_results" / f"{pdf_path.stem}_result.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        # Extract key metrics
        entries_extracted = result.get("entries_extracted", 0)
        processing_status = result.get("processing_status", "unknown")

        logger.info(f"Completed {pdf_path.name}: {entries_extracted} entries, status: {processing_status}")

        return {
            "status": "success",
            "entries_extracted": entries_extracted,
            "processing_status": processing_status,
            "json_file": str(json_file),
            "markdown_file": str(test_dir / "markdown_output" / f"{pdf_path.stem}.md") if context.markdown_content else None
        }

    except Exception as e:
        logger.error(f"Failed to process {pdf_path.name}: {e}")
        return {"status": "failed", "error": str(e)}

def save_test_summary(test_dir: Path, results: List[Dict[str, Any]], pdfs: List[Path]) -> None:
    """Save a summary of the test run."""
    summary = {
        "test_run_info": {
            "timestamp": datetime.now().isoformat(),
            "test_directory": str(test_dir),
            "total_pdfs": len(pdfs),
            "total_processed": len(results)
        },
        "results_summary": {
            "successful": len([r for r in results if r["status"] == "success"]),
            "failed": len([r for r in results if r["status"] == "failed"]),
            "total_entries_extracted": sum(r.get("entries_extracted", 0) for r in results)
        },
        "individual_results": []
    }

    # Add individual results with PDF names
    for pdf, result in zip(pdfs, results):
        individual_result = {
            "pdf_name": pdf.name,
            "pdf_size_bytes": pdf.stat().st_size,
            **result
        }
        summary["individual_results"].append(individual_result)

    # Save summary
    summary_file = test_dir / "test_summary.json"
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"\nTest Summary:")
    print(f"Total PDFs: {summary['test_run_info']['total_pdfs']}")
    print(f"Successful: {summary['results_summary']['successful']}")
    print(f"Failed: {summary['results_summary']['failed']}")
    print(f"Total Entries Extracted: {summary['results_summary']['total_entries_extracted']}")
    print(f"Results saved to: {test_dir}")

def main():
    """Main test runner function."""
    try:
        # Setup test directory and logging
        test_dir = get_test_directory()
        logger = setup_test_logging(test_dir)

        logger.info(f"Starting comprehensive PDF test run")
        logger.info(f"Test directory: {test_dir}")

        # Get list of PDFs to process
        pdf_files = get_input_pdfs()
        logger.info(f"Found {len(pdf_files)} PDFs to process")

        if not pdf_files:
            logger.warning("No PDF files found in inputs directory")
            return

        # Process each PDF
        results = []
        for i, pdf_path in enumerate(pdf_files, 1):
            logger.info(f"Processing {i}/{len(pdf_files)}: {pdf_path.name}")
            result = process_single_pdf(pdf_path, test_dir, logger)
            results.append(result)

        # Save test summary
        save_test_summary(test_dir, results, pdf_files)

        logger.info("Test run completed successfully")

    except Exception as e:
        print(f"Test run failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()