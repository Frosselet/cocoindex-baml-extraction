#!/usr/bin/env python3
"""
AWS Lambda handler for document processing pipeline.

Optimized for 15-minute timeout constraint with aggressive timeouts
and model cascading for maximum speed.
"""

import os
import sys
import json
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.pipeline.async_document_pipeline import LambdaAsyncDocumentPipeline
from src.steps.json_serialization import json_serialization_step

# Configure logging for Lambda
logger = logging.getLogger()
logger.setLevel(logging.INFO)

class LambdaTimeoutError(Exception):
    """Raised when Lambda function approaches timeout."""
    pass

async def process_document_lambda(pdf_path: str) -> Dict[str, Any]:
    """
    Process a single document in Lambda environment.

    Args:
        pdf_path: Path to the PDF file to process

    Returns:
        Dictionary with processing results
    """
    try:
        logger.info(f"Lambda processing started: {pdf_path}")

        # Convert string path to Path object
        pdf_file = Path(pdf_path)
        if not pdf_file.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        # Initialize Lambda-optimized pipeline
        pipeline = LambdaAsyncDocumentPipeline()

        # Process document with ultra-aggressive timeouts
        context = await pipeline.lambda_process_document(pdf_file)

        if not context:
            logger.error("Lambda processing failed: No context returned")
            return {
                "statusCode": 500,
                "body": json.dumps({
                    "error": "Processing failed - no context returned",
                    "success": False
                })
            }

        # Serialize to JSON
        result = json_serialization_step(context)

        # Log success metrics
        entries_count = result.get("entries_extracted", 0)
        processing_status = result.get("processing_status", "unknown")

        logger.info(f"Lambda processing completed: {entries_count} entries, status: {processing_status}")

        return {
            "statusCode": 200,
            "body": json.dumps({
                "success": True,
                "result": result
            })
        }

    except Exception as e:
        logger.error(f"Lambda processing failed: {e}")
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(e),
                "success": False
            })
        }

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    AWS Lambda handler entry point.

    Args:
        event: Lambda event data containing PDF path
        context: Lambda context object

    Returns:
        Lambda response dictionary
    """
    try:
        # Extract PDF path from event
        pdf_path = event.get("pdf_path")
        if not pdf_path:
            return {
                "statusCode": 400,
                "body": json.dumps({
                    "error": "Missing pdf_path in event",
                    "success": False
                })
            }

        # Check remaining time and adjust timeouts if needed
        remaining_time = context.get_remaining_time_in_millis() / 1000.0
        if remaining_time < 120:  # Less than 2 minutes remaining
            logger.warning(f"Very little time remaining: {remaining_time:.1f}s")

        logger.info(f"Lambda handler started with {remaining_time:.1f}s remaining")

        # Run async processing
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            result = loop.run_until_complete(process_document_lambda(pdf_path))
            return result
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Lambda handler failed: {e}")
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": f"Lambda handler error: {str(e)}",
                "success": False
            })
        }

# Local testing function
async def test_lambda_locally(pdf_path: str) -> None:
    """
    Test Lambda function locally.

    Args:
        pdf_path: Path to PDF file for testing
    """
    # Mock Lambda event
    event = {"pdf_path": pdf_path}

    # Mock Lambda context
    class MockContext:
        def get_remaining_time_in_millis(self):
            return 14 * 60 * 1000  # 14 minutes in milliseconds

    context = MockContext()

    # Call handler
    result = lambda_handler(event, context)

    # Print results
    print("Lambda Test Results:")
    print(f"Status Code: {result['statusCode']}")

    body = json.loads(result['body'])
    if result['statusCode'] == 200:
        processing_result = body['result']
        print(f"Success: {body['success']}")
        print(f"Entries Extracted: {processing_result.get('entries_extracted', 0)}")
        print(f"Processing Status: {processing_result.get('processing_status', 'unknown')}")
    else:
        print(f"Error: {body['error']}")

if __name__ == "__main__":
    # Local testing
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        asyncio.run(test_lambda_locally(pdf_path))
    else:
        print("Usage: python lambda_handler.py <pdf_path>")
        print("Example: python lambda_handler.py inputs/sample.pdf")