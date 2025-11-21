"""
CocoIndex Shipping Stem Data Schemas - Dataclass Definitions
Following official CocoIndex pattern for structured extraction
Based on shipping stem concept: vessel schedules with cargo operations
"""

import dataclasses
from typing import List


@dataclasses.dataclass
class ShippingStemEntry:
    """Individual vessel operation in a shipping stem."""
    vessel_name: str
    port_name: str
    commodity: str
    tonnage: str
    eta: str  # Estimated Time of Arrival
    etd: str  # Estimated Time of Departure
    exporter: str
    agent: str
    status: str
    berth: str
    reference: str


@dataclasses.dataclass
class ShippingStemDocument:
    """Complete shipping stem document with all vessel operations."""
    document_title: str
    stem_period: str  # Date range or period this stem covers
    port_authority: str  # CBH, Bunge, GCOP, etc.
    total_entries: int
    stem_entries: List[ShippingStemEntry]