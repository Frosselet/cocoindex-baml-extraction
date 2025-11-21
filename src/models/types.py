"""
Data models and type definitions for the document processing pipeline.
"""
from dataclasses import dataclass
from typing import List, Optional
from pathlib import Path

@dataclass
class LLMMetadata:
    """LLM model metadata for tracking actual usage vs intended"""
    llm_model_used: str  # Actually used model
    targeted_llm_model: str  # Originally intended model
    fallback_llm_models: List[str]  # Available fallback models
    fallback_reason: Optional[str] = None  # Reason for fallback if applicable

@dataclass
class TableOrientation:
    """Table orientation detection result"""
    orientation: str  # "rows" | "columns"
    confidence: float
    reasoning: str
    detected_patterns: List[str]
    llm_metadata: Optional[LLMMetadata] = None

@dataclass
class ShippingStemEntry:
    """Individual shipping manifest entry"""
    vessel_name: str
    port_name: str
    commodity: str
    tonnage: str
    eta: str
    etd: str
    exporter: str
    agent: str
    status: str
    berth: str
    reference: str

@dataclass
class ShippingStemDocument:
    """Complete shipping manifest document"""
    document_title: str
    stem_period: str
    port_authority: str
    total_entries: int
    stem_entries: List[ShippingStemEntry]
    llm_metadata: Optional[LLMMetadata] = None

@dataclass
class EmbeddingContext:
    """CocoIndex embedding context for RAG"""
    chunks: List[str]
    embeddings: List[List[float]]
    metadata: dict
    flow_id: str

@dataclass
class ProcessingContext:
    """Context passed between pipeline steps"""
    source_file: Path
    sanitized_pdf: Optional[Path] = None
    markdown_content: Optional[str] = None
    orientation: Optional[TableOrientation] = None
    embedding_context: Optional[EmbeddingContext] = None
    shipping_document: Optional[ShippingStemDocument] = None
    final_result: Optional[dict] = None