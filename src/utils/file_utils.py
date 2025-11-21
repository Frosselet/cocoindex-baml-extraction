"""
File handling utilities for the document processing pipeline.
"""
import os
import json
import hashlib
from pathlib import Path
from typing import List, Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

def ensure_directory(path: str) -> Path:
    """
    Ensure directory exists, creating it if necessary.

    Args:
        path: Directory path to ensure

    Returns:
        Path object for the directory
    """
    dir_path = Path(path)
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path

def get_file_hash(file_path: str, algorithm: str = "sha256") -> str:
    """
    Calculate file hash for deduplication and integrity checking.

    Args:
        file_path: Path to the file
        algorithm: Hashing algorithm to use

    Returns:
        Hexadecimal hash string

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If unsupported algorithm
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Select hash function
    if algorithm.lower() == "md5":
        hash_func = hashlib.md5()
    elif algorithm.lower() == "sha1":
        hash_func = hashlib.sha1()
    elif algorithm.lower() == "sha256":
        hash_func = hashlib.sha256()
    else:
        raise ValueError(f"Unsupported hash algorithm: {algorithm}")

    # Calculate hash
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hash_func.update(chunk)

    return hash_func.hexdigest()

def find_pdf_files(directory: str, recursive: bool = True) -> List[str]:
    """
    Find all PDF files in a directory.

    Args:
        directory: Directory to search
        recursive: Whether to search subdirectories

    Returns:
        List of PDF file paths
    """
    dir_path = Path(directory)
    if not dir_path.exists():
        logger.warning(f"Directory not found: {directory}")
        return []

    pattern = "**/*.pdf" if recursive else "*.pdf"
    pdf_files = [str(path) for path in dir_path.glob(pattern)]

    logger.info(f"Found {len(pdf_files)} PDF files in {directory}")
    return sorted(pdf_files)

def save_json_safely(data: Dict[str, Any], file_path: str, backup: bool = True) -> bool:
    """
    Save JSON data with optional backup of existing files.

    Args:
        data: Data to save as JSON
        file_path: Path to save the file
        backup: Whether to backup existing files

    Returns:
        True if successful, False otherwise
    """
    try:
        path = Path(file_path)
        ensure_directory(str(path.parent))

        # Backup existing file if requested
        if backup and path.exists():
            backup_path = path.with_suffix(f".backup{path.suffix}")
            path.rename(backup_path)
            logger.debug(f"Backed up existing file to: {backup_path}")

        # Write new file
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.debug(f"JSON saved successfully: {file_path}")
        return True

    except Exception as e:
        logger.error(f"Failed to save JSON to {file_path}: {e}")
        return False

def load_json_safely(file_path: str) -> Optional[Dict[str, Any]]:
    """
    Load JSON data with error handling.

    Args:
        file_path: Path to the JSON file

    Returns:
        Loaded data or None if failed
    """
    try:
        path = Path(file_path)
        if not path.exists():
            logger.warning(f"JSON file not found: {file_path}")
            return None

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        logger.debug(f"JSON loaded successfully: {file_path}")
        return data

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in {file_path}: {e}")
        return None
    except Exception as e:
        logger.error(f"Failed to load JSON from {file_path}: {e}")
        return None

def clean_filename(filename: str, replacement: str = "_") -> str:
    """
    Clean filename by removing or replacing invalid characters.

    Args:
        filename: Original filename
        replacement: Character to use for replacements

    Returns:
        Cleaned filename
    """
    # Characters that are problematic in filenames
    invalid_chars = '<>:"/\\|?*'

    cleaned = filename
    for char in invalid_chars:
        cleaned = cleaned.replace(char, replacement)

    # Remove multiple consecutive replacement characters
    while replacement + replacement in cleaned:
        cleaned = cleaned.replace(replacement + replacement, replacement)

    return cleaned.strip(replacement)

def get_file_info(file_path: str) -> Dict[str, Any]:
    """
    Get comprehensive file information.

    Args:
        file_path: Path to the file

    Returns:
        Dictionary with file information
    """
    try:
        path = Path(file_path)
        if not path.exists():
            return {"exists": False, "error": "File not found"}

        stat = path.stat()

        return {
            "exists": True,
            "path": str(path.resolve()),
            "name": path.name,
            "stem": path.stem,
            "suffix": path.suffix,
            "size_bytes": stat.st_size,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "created": stat.st_ctime,
            "modified": stat.st_mtime,
            "is_file": path.is_file(),
            "is_directory": path.is_dir(),
            "parent": str(path.parent)
        }

    except Exception as e:
        return {"exists": False, "error": str(e)}

def create_output_path(
    input_path: str,
    output_dir: str,
    suffix: str = "",
    extension: str = ".json"
) -> str:
    """
    Create standardized output file path.

    Args:
        input_path: Path to the input file
        output_dir: Output directory
        suffix: Optional suffix to add to filename
        extension: File extension for output

    Returns:
        Generated output file path
    """
    input_file = Path(input_path)
    output_directory = ensure_directory(output_dir)

    # Create output filename
    base_name = input_file.stem
    if suffix:
        output_name = f"{base_name}_{suffix}{extension}"
    else:
        output_name = f"{base_name}{extension}"

    output_path = output_directory / clean_filename(output_name)
    return str(output_path)

def cleanup_temp_files(temp_dir: str, pattern: str = "*", max_age_hours: int = 24):
    """
    Clean up temporary files older than specified age.

    Args:
        temp_dir: Directory containing temp files
        pattern: File pattern to match (glob pattern)
        max_age_hours: Maximum age in hours before deletion
    """
    try:
        import time

        temp_path = Path(temp_dir)
        if not temp_path.exists():
            return

        current_time = time.time()
        max_age_seconds = max_age_hours * 3600

        deleted_count = 0
        for file_path in temp_path.glob(pattern):
            if file_path.is_file():
                file_age = current_time - file_path.stat().st_mtime
                if file_age > max_age_seconds:
                    try:
                        file_path.unlink()
                        deleted_count += 1
                    except Exception as e:
                        logger.warning(f"Failed to delete temp file {file_path}: {e}")

        if deleted_count > 0:
            logger.info(f"Cleaned up {deleted_count} temp files from {temp_dir}")

    except Exception as e:
        logger.error(f"Temp file cleanup failed: {e}")