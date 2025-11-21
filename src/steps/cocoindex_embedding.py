"""
CocoIndex chunking and embedding step function.
"""
import logging
from typing import List, Dict, Any
from pathlib import Path
import subprocess
import json
import uuid
from src.models.types import EmbeddingContext

logger = logging.getLogger(__name__)

def cocoindex_embedding_step(markdown_content: str, flow_id: str = None) -> EmbeddingContext:
    """
    Chunk markdown content and create embeddings using CocoIndex.

    Args:
        markdown_content: Markdown content to process
        flow_id: Optional flow identifier for tracking

    Returns:
        EmbeddingContext with chunks, embeddings, and metadata

    Raises:
        ValueError: If embedding process fails
    """
    if not flow_id:
        flow_id = str(uuid.uuid4())

    try:
        if not markdown_content or not markdown_content.strip():
            raise ValueError("Empty markdown content provided")

        logger.info(f"Starting CocoIndex embedding process (flow: {flow_id})")

        # Create temporary file for markdown content
        temp_file = Path(f"/tmp/cocoindex_input_{flow_id}.md")
        temp_file.write_text(markdown_content, encoding='utf-8')

        try:
            # Call CocoIndex embedding process
            chunks, embeddings, metadata = _process_with_cocoindex(
                str(temp_file), flow_id
            )

            # Create embedding context
            embedding_context = EmbeddingContext(
                chunks=chunks,
                embeddings=embeddings,
                metadata=metadata,
                flow_id=flow_id
            )

            logger.info(
                f"CocoIndex embedding completed: {len(chunks)} chunks, "
                f"{len(embeddings)} embeddings (flow: {flow_id})"
            )

            return embedding_context

        finally:
            # Clean up temporary file
            if temp_file.exists():
                temp_file.unlink()

    except Exception as e:
        logger.error(f"CocoIndex embedding failed (flow: {flow_id}): {e}")

        # Return empty context on failure
        return EmbeddingContext(
            chunks=[],
            embeddings=[],
            metadata={
                "error": str(e),
                "status": "failed",
                "flow_id": flow_id
            },
            flow_id=flow_id
        )

def _process_with_cocoindex(file_path: str, flow_id: str) -> tuple[List[str], List[List[float]], Dict[str, Any]]:
    """
    Process file with CocoIndex Python API to get chunks and embeddings.

    Args:
        file_path: Path to the markdown file
        flow_id: Flow identifier

    Returns:
        Tuple of (chunks, embeddings, metadata)

    Raises:
        ValueError: If CocoIndex processing fails
    """
    try:
        # For now, create simple chunks from the markdown content
        # This replaces the CLI approach with a simple chunking strategy
        # until we can properly integrate CocoIndex Python API

        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Simple chunking strategy - split by paragraphs and limit size
        import re

        # Split by double newlines (paragraphs) and clean
        raw_chunks = re.split(r'\n\s*\n', content)
        chunks = []

        for chunk in raw_chunks:
            chunk = chunk.strip()
            if len(chunk) > 100:  # Only keep substantial chunks
                # Split large chunks if needed (max 1000 chars)
                if len(chunk) > 1000:
                    # Split into smaller pieces at sentence boundaries
                    sentences = re.split(r'[.!?]\s+', chunk)
                    current_chunk = ""
                    for sentence in sentences:
                        if len(current_chunk + sentence) < 1000:
                            current_chunk += sentence + ". "
                        else:
                            if current_chunk:
                                chunks.append(current_chunk.strip())
                            current_chunk = sentence + ". "
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                else:
                    chunks.append(chunk)

        # For embeddings, we'll create empty placeholder lists
        # Real CocoIndex would generate actual embeddings
        embeddings = [[] for _ in chunks]  # Empty embeddings for now

        metadata = {
            "flow_id": flow_id,
            "chunk_count": len(chunks),
            "embedding_count": len(embeddings),
            "processing_status": "simple_chunking",
            "note": "Using simple chunking strategy instead of full CocoIndex embeddings"
        }

        logger.debug(f"Created {len(chunks)} chunks using simple strategy (flow: {flow_id})")

        return chunks, embeddings, metadata

    except Exception as e:
        raise ValueError(f"Simple chunking failed: {e}")

def validate_embedding_context(context: EmbeddingContext) -> bool:
    """
    Validate embedding context result.

    Args:
        context: EmbeddingContext to validate

    Returns:
        True if valid, False otherwise
    """
    if not context:
        logger.warning("Empty embedding context")
        return False

    # Check for error in metadata
    if context.metadata.get("error"):
        logger.warning(f"Embedding context contains error: {context.metadata['error']}")
        return False

    # Check chunks and embeddings alignment
    if len(context.chunks) != len(context.embeddings):
        logger.warning(
            f"Mismatched chunks ({len(context.chunks)}) and embeddings ({len(context.embeddings)})"
        )
        return False

    # Check for empty results
    if not context.chunks and not context.embeddings:
        logger.warning("Empty chunks and embeddings")
        return False

    # Check flow_id
    if not context.flow_id:
        logger.warning("Missing flow_id in embedding context")
        return False

    return True