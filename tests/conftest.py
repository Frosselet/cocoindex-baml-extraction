"""
Shared pytest fixtures and configuration for CocoIndex tests
"""

import os
import pytest
import tempfile
from pathlib import Path
from typing import Dict, Optional


@pytest.fixture(scope="session", autouse=True)
def load_environment():
    """
    Load environment variables from .env file if it exists.
    This runs once per test session.
    """
    env_file = Path('.env')
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value


@pytest.fixture
def api_key() -> Optional[str]:
    """
    Provide OpenAI API key for tests that require it.
    Returns None if no API key is available.
    """
    return os.getenv("OPENAI_API_KEY")


@pytest.fixture
def sample_pdf_path() -> Path:
    """
    Path to a sample PDF file for testing.
    """
    return Path("pdf_documents/shipping-stem-2025-11-13.pdf")


@pytest.fixture
def temp_directory():
    """
    Create a temporary directory for test outputs.
    Automatically cleaned up after the test.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)


@pytest.fixture
def mock_pdf_content() -> str:
    """
    Sample PDF content (as markdown) for testing without API calls.
    """
    return """
# SHIPPING STEM
## Thursday, 13 November 2025

| Vessel | Port | Cargo | Tonnage | Status |
|--------|------|-------|---------|---------|
| MV TEST | Gladstone | Wheat | 50,000 | Loading |
| MV SAMPLE | Mackay | Barley | 25,000 | Accepted |
    """.strip()


@pytest.fixture
def sample_extraction_result() -> Dict:
    """
    Sample structured extraction result for testing.
    """
    return {
        "document_title": "SHIPPING STEM",
        "reporting_period": "Thursday, 13 November 2025",
        "port_name": "Multiple Australian Ports",
        "schedules": [
            {
                "date": "Nov 25",
                "vessel_name": "MV TEST",
                "port": "Gladstone",
                "cargo": "Wheat",
                "tonnage": "50,000",
                "status": "Loading"
            }
        ],
        "key_insights": [
            "Major grain export operations scheduled",
            "Multiple Australian ports involved"
        ]
    }


# Skip markers for conditional tests
def pytest_configure(config):
    """
    Configure custom markers for conditional test skipping.
    """
    config.addinivalue_line(
        "markers", "requires_api: mark test as requiring API access"
    )
    config.addinivalue_line(
        "markers", "requires_pdf: mark test as requiring PDF files"
    )


def pytest_collection_modifyitems(config, items):
    """
    Automatically mark and skip tests based on requirements.
    """
    # Skip API tests if no API key available
    if not os.getenv("OPENAI_API_KEY"):
        skip_api = pytest.mark.skip(reason="OPENAI_API_KEY not available")
        for item in items:
            if "requires_api" in item.keywords:
                item.add_marker(skip_api)

    # Skip PDF tests if PDF directory doesn't exist
    if not Path("pdf_documents").exists():
        skip_pdf = pytest.mark.skip(reason="pdf_documents directory not found")
        for item in items:
            if "requires_pdf" in item.keywords:
                item.add_marker(skip_pdf)