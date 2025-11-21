"""
PDF sanitization step function for Microsoft-generated PDFs.
"""
from pathlib import Path
from typing import Optional
import logging
import shutil
import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

def sanitize_pdf_step(pdf_path: str) -> str:
    """
    Sanitize PDF for processing, especially Microsoft-generated PDFs.

    Args:
        pdf_path: Path to the input PDF file

    Returns:
        Path to the sanitized PDF file

    Raises:
        FileNotFoundError: If input PDF doesn't exist
        ValueError: If PDF cannot be processed
    """
    input_path = Path(pdf_path)
    if not input_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    # Create sanitized filename
    sanitized_name = f"{input_path.stem}_sanitized{input_path.suffix}"
    output_path = input_path.parent / sanitized_name

    try:
        # Open and re-save PDF to sanitize it
        doc = fitz.open(pdf_path)

        # Check if this is a Microsoft-generated PDF (basic heuristic)
        metadata = doc.metadata
        is_microsoft = any(
            'microsoft' in str(value).lower()
            for value in metadata.values()
            if value
        )

        if is_microsoft:
            logger.info(f"Detected Microsoft-generated PDF: {pdf_path}")

            # Create new document and copy pages to sanitize
            new_doc = fitz.open()
            for page_num in range(doc.page_count):
                page = doc[page_num]
                new_doc.new_page(width=page.rect.width, height=page.rect.height)
                new_doc[-1].show_pdf_page(page.rect, doc, page_num)

            # Save sanitized version
            new_doc.save(str(output_path))
            new_doc.close()
            logger.info(f"Sanitized PDF saved: {output_path}")
        else:
            # For non-Microsoft PDFs, just copy the file
            shutil.copy2(pdf_path, output_path)
            logger.info(f"Non-Microsoft PDF copied: {output_path}")

        doc.close()
        return str(output_path)

    except Exception as e:
        logger.error(f"Failed to sanitize PDF {pdf_path}: {e}")
        # If sanitization fails, return original path
        return pdf_path