#!/usr/bin/env python3
"""
Async test runner for document processing pipeline optimized for AWS Lambda.

This script processes PDFs concurrently with aggressive timeouts to simulate
Lambda environment constraints and test performance improvements.
"""

import os
import sys
import json
import asyncio
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.pipeline.async_document_pipeline import AsyncDocumentProcessingPipeline
from src.models.types import ProcessingContext

def get_test_directory() -> Path:
    """Get or create the async test output directory."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    test_dir = Path("outputs/test_runs") / f"{timestamp}_async_test"

    # Create subdirectories
    (test_dir / "json_results").mkdir(parents=True, exist_ok=True)
    (test_dir / "markdown_output").mkdir(parents=True, exist_ok=True)
    (test_dir / "logs").mkdir(parents=True, exist_ok=True)
    (test_dir / "sanitized_pdfs").mkdir(parents=True, exist_ok=True)

    return test_dir

def get_input_pdfs(max_pdfs: int = None) -> List[Path]:
    """Get list of PDF files to process (excluding sanitized versions)."""
    inputs_dir = Path("inputs")
    if not inputs_dir.exists():
        raise ValueError("Inputs directory not found")

    # Get all PDF files, excluding sanitized versions
    pdf_files = []
    for pdf_file in inputs_dir.glob("*.pdf"):
        if not pdf_file.name.endswith("_sanitized.pdf"):
            pdf_files.append(pdf_file)

    # Limit number of PDFs if specified
    if max_pdfs:
        pdf_files = sorted(pdf_files)[:max_pdfs]

    return sorted(pdf_files)

def setup_async_test_logging(test_dir: Path) -> logging.Logger:
    """Set up logging for the async test run."""
    log_file = test_dir / "logs" / "async_test_run.log"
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

async def process_single_pdf_async(
    pdf_path: Path,
    test_dir: Path,
    logger: logging.Logger,
    pipeline: AsyncDocumentProcessingPipeline
) -> Dict[str, Any]:
    """Process a single PDF asynchronously and save results."""
    logger.info(f"Processing (async): {pdf_path.name}")
    start_time = asyncio.get_event_loop().time()

    try:
        # Process the PDF asynchronously
        context = await pipeline.process_document_async(pdf_path)

        if not context:
            logger.error(f"Failed to process {pdf_path.name}: No context returned")
            return {"status": "failed", "error": "No context returned", "processing_time": 0}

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
        processing_time = asyncio.get_event_loop().time() - start_time

        logger.info(
            f"Completed (async) {pdf_path.name}: {entries_extracted} entries, "
            f"status: {processing_status}, time: {processing_time:.1f}s"
        )

        return {
            "status": "success",
            "entries_extracted": entries_extracted,
            "processing_status": processing_status,
            "processing_time": processing_time,
            "json_file": str(json_file),
            "markdown_file": str(test_dir / "markdown_output" / f"{pdf_path.stem}.md") if context.markdown_content else None
        }

    except Exception as e:
        processing_time = asyncio.get_event_loop().time() - start_time
        logger.error(f"Failed to process {pdf_path.name}: {e}")
        return {
            "status": "failed",
            "error": str(e),
            "processing_time": processing_time
        }

async def run_async_test(
    pdf_files: List[Path],
    test_dir: Path,
    logger: logging.Logger,
    max_concurrent: int = 2
) -> List[Dict[str, Any]]:
    """Run async processing test with controlled concurrency."""
    logger.info(f"Starting async test with {max_concurrent} max concurrent processes")

    # Initialize async pipeline
    pipeline = AsyncDocumentProcessingPipeline()

    # Process all PDFs concurrently
    if len(pdf_files) <= max_concurrent:
        # Process all at once
        tasks = [
            process_single_pdf_async(pdf_path, test_dir, logger, pipeline)
            for pdf_path in pdf_files
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
    else:
        # Process in batches to control concurrency
        results = []
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_with_semaphore(pdf_path: Path):
            async with semaphore:
                return await process_single_pdf_async(pdf_path, test_dir, logger, pipeline)

        tasks = [process_with_semaphore(pdf_path) for pdf_path in pdf_files]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    # Handle exceptions in results
    processed_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"PDF {pdf_files[i].name} failed with exception: {result}")
            processed_results.append({
                "status": "failed",
                "error": str(result),
                "processing_time": 0
            })
        else:
            processed_results.append(result)

    return processed_results

def save_async_test_summary(
    test_dir: Path,
    results: List[Dict[str, Any]],
    pdfs: List[Path],
    total_time: float
) -> None:
    """Save a summary of the async test run."""
    summary = {
        "test_run_info": {
            "timestamp": datetime.now().isoformat(),
            "test_directory": str(test_dir),
            "test_type": "async_concurrent",
            "total_pdfs": len(pdfs),
            "total_processed": len(results),
            "total_processing_time": total_time
        },
        "results_summary": {
            "successful": len([r for r in results if r["status"] == "success"]),
            "failed": len([r for r in results if r["status"] == "failed"]),
            "total_entries_extracted": sum(r.get("entries_extracted", 0) for r in results),
            "average_processing_time": sum(r.get("processing_time", 0) for r in results) / len(results) if results else 0,
            "fastest_processing_time": min(r.get("processing_time", 0) for r in results) if results else 0,
            "slowest_processing_time": max(r.get("processing_time", 0) for r in results) if results else 0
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
    summary_file = test_dir / "async_test_summary.json"
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"\nAsync Test Summary:")
    print(f"Total PDFs: {summary['test_run_info']['total_pdfs']}")
    print(f"Successful: {summary['results_summary']['successful']}")
    print(f"Failed: {summary['results_summary']['failed']}")
    print(f"Total Entries Extracted: {summary['results_summary']['total_entries_extracted']}")
    print(f"Total Processing Time: {total_time:.1f}s")
    print(f"Average Time per PDF: {summary['results_summary']['average_processing_time']:.1f}s")
    print(f"Fastest PDF: {summary['results_summary']['fastest_processing_time']:.1f}s")
    print(f"Slowest PDF: {summary['results_summary']['slowest_processing_time']:.1f}s")
    print(f"Results saved to: {test_dir}")

async def main():
    """Main async test runner function."""
    try:
        # Parse command line arguments for test limits
        max_pdfs = None
        max_concurrent = 2  # Conservative default for testing

        if len(sys.argv) > 1:
            max_pdfs = int(sys.argv[1])
        if len(sys.argv) > 2:
            max_concurrent = int(sys.argv[2])

        # Setup test directory and logging
        test_dir = get_test_directory()
        logger = setup_async_test_logging(test_dir)

        logger.info(f"Starting async PDF test run")
        logger.info(f"Test directory: {test_dir}")
        logger.info(f"Max PDFs: {max_pdfs or 'all'}")
        logger.info(f"Max concurrent: {max_concurrent}")

        # Get list of PDFs to process
        pdf_files = get_input_pdfs(max_pdfs)
        logger.info(f"Found {len(pdf_files)} PDFs to process")

        if not pdf_files:
            logger.warning("No PDF files found in inputs directory")
            return

        # Run async processing test
        start_time = asyncio.get_event_loop().time()
        results = await run_async_test(pdf_files, test_dir, logger, max_concurrent)
        total_time = asyncio.get_event_loop().time() - start_time

        # Save test summary
        save_async_test_summary(test_dir, results, pdf_files, total_time)

        logger.info("Async test run completed successfully")

    except Exception as e:
        print(f"Async test run failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())