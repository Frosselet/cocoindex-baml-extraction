"""
PDF to markdown conversion step function using our helper.
"""
from pathlib import Path
import logging
import fitz  # PyMuPDF
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

def pdf_to_markdown_step(pdf_path: str) -> str:
    """
    Convert PDF to markdown with spatial-aware extraction.

    Args:
        pdf_path: Path to the PDF file

    Returns:
        Markdown content as string

    Raises:
        FileNotFoundError: If PDF doesn't exist
        ValueError: If PDF cannot be processed
    """
    input_path = Path(pdf_path)
    if not input_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    try:
        doc = fitz.open(pdf_path)
        markdown_content = []

        for page_num in range(doc.page_count):
            page = doc[page_num]
            page_content = _extract_page_to_markdown(page, page_num + 1)
            if page_content.strip():
                markdown_content.append(page_content)

        doc.close()

        if not markdown_content:
            raise ValueError(f"No content extracted from PDF: {pdf_path}")

        result = "\n\n".join(markdown_content)
        logger.info(f"Converted PDF to markdown: {len(result)} characters")
        return result

    except Exception as e:
        logger.error(f"Failed to convert PDF to markdown {pdf_path}: {e}")
        raise ValueError(f"PDF conversion failed: {e}")

def _extract_page_to_markdown(page, page_num: int) -> str:
    """
    Extract a single page to markdown format with spatial awareness.

    Args:
        page: PyMuPDF page object
        page_num: Page number for reference

    Returns:
        Markdown content for the page
    """
    markdown_lines = [f"# Page {page_num}\n"]

    # Get text blocks with position information
    blocks = page.get_text("dict")["blocks"]

    # Sort blocks by position (top to bottom, left to right)
    text_blocks = [
        block for block in blocks
        if "lines" in block and block["lines"]
    ]
    text_blocks.sort(key=lambda b: (b["bbox"][1], b["bbox"][0]))

    # Extract tables if present
    tables = page.find_tables()
    if tables:
        markdown_lines.append("## Tables\n")
        for i, table in enumerate(tables):
            markdown_lines.append(f"### Table {i + 1}\n")
            try:
                table_data = table.extract()
                markdown_table = _format_table_as_markdown(table_data)
                markdown_lines.append(markdown_table)
            except Exception as e:
                logger.warning(f"Failed to extract table {i + 1} on page {page_num}: {e}")
                markdown_lines.append("*Table extraction failed*\n")

    # Extract regular text
    if text_blocks:
        markdown_lines.append("## Text Content\n")
        for block in text_blocks:
            block_text = ""
            for line in block["lines"]:
                line_text = ""
                for span in line["spans"]:
                    text = span["text"].strip()
                    if text:
                        # Apply basic formatting based on font properties
                        font_flags = span.get("flags", 0)
                        if font_flags & 16:  # Bold
                            text = f"**{text}**"
                        if font_flags & 2:   # Italic
                            text = f"*{text}*"
                        line_text += text + " "

                if line_text.strip():
                    block_text += line_text.strip() + "\n"

            if block_text.strip():
                markdown_lines.append(block_text)

    return "\n".join(markdown_lines)

def _format_table_as_markdown(table_data: List[List[str]]) -> str:
    """
    Format table data as markdown table.

    Args:
        table_data: 2D list of table cell values

    Returns:
        Markdown formatted table
    """
    if not table_data or not table_data[0]:
        return "*Empty table*\n"

    # Clean and prepare data
    cleaned_data = []
    for row in table_data:
        cleaned_row = [str(cell).strip() if cell else "" for cell in row]
        cleaned_data.append(cleaned_row)

    if not cleaned_data:
        return "*No table data*\n"

    # Get maximum column count
    max_cols = max(len(row) for row in cleaned_data) if cleaned_data else 0
    if max_cols == 0:
        return "*No table columns*\n"

    # Pad rows to have same number of columns
    for row in cleaned_data:
        while len(row) < max_cols:
            row.append("")

    # Create markdown table
    markdown_lines = []

    # Header row
    header = "| " + " | ".join(cleaned_data[0][:max_cols]) + " |"
    markdown_lines.append(header)

    # Separator row
    separator = "| " + " | ".join(["---"] * max_cols) + " |"
    markdown_lines.append(separator)

    # Data rows
    for row in cleaned_data[1:]:
        row_md = "| " + " | ".join(row[:max_cols]) + " |"
        markdown_lines.append(row_md)

    return "\n".join(markdown_lines) + "\n\n"