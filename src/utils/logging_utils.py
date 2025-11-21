"""
Logging utilities for the document processing pipeline.
"""
import logging
import sys
from pathlib import Path
from typing import Optional
import json
from datetime import datetime

def setup_pipeline_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    include_flow_id: bool = True
) -> logging.Logger:
    """
    Setup logging for the pipeline with consistent formatting.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional path to log file
        include_flow_id: Whether to include flow ID in log format

    Returns:
        Configured logger instance
    """
    # Configure root logger
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Clear existing handlers
    logger.handlers.clear()

    # Create formatter
    if include_flow_id:
        log_format = '%(asctime)s - %(name)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s'
    else:
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

    formatter = logging.Formatter(log_format, datefmt='%Y-%m-%d %H:%M:%S')

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (optional)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger

class FlowLogger:
    """
    Logger wrapper that automatically includes flow ID in messages.
    """

    def __init__(self, flow_id: str, logger_name: str = None):
        """
        Initialize flow logger.

        Args:
            flow_id: Flow identifier to include in messages
            logger_name: Name for the logger (defaults to calling module)
        """
        self.flow_id = flow_id
        self.logger = logging.getLogger(logger_name or __name__)

    def _format_message(self, message: str) -> str:
        """Add flow ID to message."""
        return f"[{self.flow_id}] {message}"

    def debug(self, message: str, **kwargs):
        """Log debug message with flow ID."""
        self.logger.debug(self._format_message(message), **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message with flow ID."""
        self.logger.info(self._format_message(message), **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message with flow ID."""
        self.logger.warning(self._format_message(message), **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message with flow ID."""
        self.logger.error(self._format_message(message), **kwargs)

    def exception(self, message: str, **kwargs):
        """Log exception message with flow ID."""
        self.logger.exception(self._format_message(message), **kwargs)

def log_pipeline_step(step_name: str, flow_id: str, duration: Optional[float] = None):
    """
    Log pipeline step completion.

    Args:
        step_name: Name of the completed step
        flow_id: Flow identifier
        duration: Optional step duration in seconds
    """
    logger = logging.getLogger(__name__)
    if duration:
        logger.info(f"[{flow_id}] Completed {step_name} in {duration:.2f}s")
    else:
        logger.info(f"[{flow_id}] Completed {step_name}")

def log_processing_summary(results: dict, flow_id: str):
    """
    Log processing summary.

    Args:
        results: Processing results dictionary
        flow_id: Flow identifier
    """
    logger = logging.getLogger(__name__)

    status = results.get('processing_status', 'unknown')
    entries = results.get('entries_extracted', 0)
    source = results.get('source_file', 'unknown')

    logger.info(
        f"[{flow_id}] Processing summary - File: {source}, "
        f"Status: {status}, Entries: {entries}"
    )

def create_processing_log(
    flow_id: str,
    results: dict,
    log_dir: str = "logs"
) -> str:
    """
    Create a detailed processing log file.

    Args:
        flow_id: Flow identifier
        results: Processing results dictionary
        log_dir: Directory for log files

    Returns:
        Path to the created log file
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_path / f"processing_{flow_id}_{timestamp}.json"

    # Prepare log data
    log_data = {
        "flow_id": flow_id,
        "timestamp": datetime.now().isoformat(),
        "processing_results": results,
        "metadata": {
            "log_version": "1.0",
            "created_by": "document_processing_pipeline"
        }
    }

    # Save log file
    with open(log_file, 'w', encoding='utf-8') as f:
        json.dump(log_data, f, indent=2, ensure_ascii=False)

    return str(log_file)