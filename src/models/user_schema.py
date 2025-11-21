"""
User Schema Specification for Dynamic Data Extraction

This module defines the interface for users to specify custom column schemas
for document extraction using the dynamic BAML extraction pipeline.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum


class ColumnType(Enum):
    """Supported column types for user specifications."""
    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    DATE = "date"
    CURRENCY = "currency"
    EMAIL = "email"
    PHONE = "phone"
    URL = "url"
    BOOLEAN = "boolean"
    TEXT = "text"  # For longer text fields


@dataclass
class ColumnSpec:
    """Specification for a single column to extract."""
    name: str  # Column name (will be used as key in output)
    type: ColumnType  # Data type
    description: Optional[str] = None  # Optional description to help extraction
    required: bool = True  # Whether this column must have data
    examples: List[str] = field(default_factory=list)  # Example values to guide extraction

    def __post_init__(self):
        """Validate the column specification."""
        if not self.name or not self.name.strip():
            raise ValueError("Column name cannot be empty")

        # Clean up name - remove spaces, convert to snake_case
        self.name = self.name.strip().lower().replace(' ', '_').replace('-', '_')

        if not isinstance(self.type, ColumnType):
            # Try to convert string to ColumnType
            if isinstance(self.type, str):
                try:
                    self.type = ColumnType(self.type.lower())
                except ValueError:
                    raise ValueError(f"Invalid column type: {self.type}")


@dataclass
class UserSchema:
    """Complete user schema specification for document extraction."""
    schema_name: str  # Name for this schema
    description: Optional[str] = None  # Description of what this schema extracts
    columns: List[ColumnSpec] = field(default_factory=list)
    extraction_instructions: Optional[str] = None  # Additional extraction guidance

    def __post_init__(self):
        """Validate the schema."""
        if not self.schema_name or not self.schema_name.strip():
            raise ValueError("Schema name cannot be empty")

        if not self.columns:
            raise ValueError("Schema must have at least one column")

        # Check for duplicate column names
        column_names = [col.name for col in self.columns]
        if len(column_names) != len(set(column_names)):
            raise ValueError("Duplicate column names found")

    def to_baml_specifications(self) -> str:
        """
        Convert user schema to BAML column specifications string.

        Returns:
            Formatted string for use in BAML prompt
        """
        spec_lines = []

        for col in self.columns:
            line = f"- {col.name} ({col.type.value})"

            if col.description:
                line += f": {col.description}"

            if col.examples:
                examples_str = ", ".join(f'"{ex}"' for ex in col.examples[:3])  # Limit to 3 examples
                line += f" [Examples: {examples_str}]"

            if not col.required:
                line += " (Optional)"

            spec_lines.append(line)

        result = "\n".join(spec_lines)

        if self.extraction_instructions:
            result += f"\n\nAdditional Instructions:\n{self.extraction_instructions}"

        return result

    def to_dict(self) -> Dict[str, Any]:
        """Convert schema to dictionary for JSON serialization."""
        return {
            "schema_name": self.schema_name,
            "description": self.description,
            "columns": [
                {
                    "name": col.name,
                    "type": col.type.value,
                    "description": col.description,
                    "required": col.required,
                    "examples": col.examples
                }
                for col in self.columns
            ],
            "extraction_instructions": self.extraction_instructions
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UserSchema':
        """Create schema from dictionary (e.g., loaded from JSON)."""
        columns = []
        for col_data in data.get("columns", []):
            column = ColumnSpec(
                name=col_data["name"],
                type=ColumnType(col_data["type"]),
                description=col_data.get("description"),
                required=col_data.get("required", True),
                examples=col_data.get("examples", [])
            )
            columns.append(column)

        return cls(
            schema_name=data["schema_name"],
            description=data.get("description"),
            columns=columns,
            extraction_instructions=data.get("extraction_instructions")
        )


# Predefined schemas for common use cases
SHIPPING_STEM_SCHEMA = UserSchema(
    schema_name="shipping_stem",
    description="Extract shipping manifest and vessel scheduling data",
    columns=[
        ColumnSpec("vessel_name", ColumnType.STRING, "Name of the ship or vessel", examples=["MV OCEAN EMERALD", "MV CANO"]),
        ColumnSpec("port_name", ColumnType.STRING, "Port where operation occurs", examples=["Geelong", "Portland"]),
        ColumnSpec("commodity", ColumnType.STRING, "Type of cargo", examples=["WHEAT", "BARLEY", "CANOLA"]),
        ColumnSpec("tonnage", ColumnType.NUMBER, "Weight/quantity of cargo", examples=["36,000.00", "30,000"]),
        ColumnSpec("eta", ColumnType.DATE, "Estimated Time of Arrival", examples=["23/09/2025", "15/10/2025 3:00"]),
        ColumnSpec("etd", ColumnType.DATE, "Estimated Time of Departure", examples=["1/10/2025", "TBA"]),
        ColumnSpec("exporter", ColumnType.STRING, "Company exporting the cargo", examples=["RIORDAN GROUP PTY LTD"]),
        ColumnSpec("agent", ColumnType.STRING, "Shipping agent or representative", required=False),
        ColumnSpec("status", ColumnType.STRING, "Current status", examples=["loading", "completed", "scheduled"]),
        ColumnSpec("berth", ColumnType.STRING, "Berth number or location", required=False),
        ColumnSpec("reference", ColumnType.STRING, "Reference number or identifier", examples=["24341", "24415"])
    ],
    extraction_instructions="Extract all shipping entries from vessel schedules, manifests, or stem documents."
)

FINANCIAL_TRANSACTIONS_SCHEMA = UserSchema(
    schema_name="financial_transactions",
    description="Extract financial transaction data",
    columns=[
        ColumnSpec("date", ColumnType.DATE, "Transaction date"),
        ColumnSpec("amount", ColumnType.CURRENCY, "Transaction amount"),
        ColumnSpec("description", ColumnType.TEXT, "Transaction description"),
        ColumnSpec("account", ColumnType.STRING, "Account number or name"),
        ColumnSpec("reference", ColumnType.STRING, "Transaction reference", required=False)
    ]
)

CONTACT_INFO_SCHEMA = UserSchema(
    schema_name="contact_information",
    description="Extract contact information and addresses",
    columns=[
        ColumnSpec("name", ColumnType.STRING, "Full name"),
        ColumnSpec("email", ColumnType.EMAIL, "Email address", required=False),
        ColumnSpec("phone", ColumnType.PHONE, "Phone number", required=False),
        ColumnSpec("company", ColumnType.STRING, "Company name", required=False),
        ColumnSpec("address", ColumnType.TEXT, "Full address", required=False)
    ]
)


def create_custom_schema_from_simple_list(
    schema_name: str,
    column_names: List[str],
    description: Optional[str] = None
) -> UserSchema:
    """
    Create a simple schema from just a list of column names.
    All columns will be string type and required.

    Args:
        schema_name: Name for the schema
        column_names: List of column names
        description: Optional description

    Returns:
        UserSchema with string columns
    """
    columns = [
        ColumnSpec(name=name, type=ColumnType.STRING)
        for name in column_names
    ]

    return UserSchema(
        schema_name=schema_name,
        description=description or f"Extract {', '.join(column_names)}",
        columns=columns
    )