"""
Generated Python Client Models

This file is auto-generated from openapi.yaml using datamodel-code-generator.
Do not edit manually - run `poetry run python scripts/generate_client.py` to regenerate.

For manual usage until generation is run:
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated, List, Optional, Union

from pydantic import BaseModel, Field


# =============================================================================
# Enums
# =============================================================================


class EntityType(str, Enum):
    """Type of biomedical entity."""

    DISEASE = "Disease"
    DRUG = "Drug"
    GENE = "Gene"


class RelationType(str, Enum):
    """Type of relationship between entities."""

    TREATS = "TREATS"
    ASSOCIATES_WITH = "ASSOCIATES_WITH"
    TARGETS = "TARGETS"
    INTERACTS_WITH = "INTERACTS_WITH"
    REGULATES = "REGULATES"
    CAUSES = "CAUSES"


class IngestionStatus(str, Enum):
    """Status of an ingestion job."""

    PENDING = "pending"
    FETCHING = "fetching"
    EXTRACTING = "extracting"
    WRITING = "writing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


# =============================================================================
# Common Models
# =============================================================================


class ExternalIds(BaseModel):
    """External database identifiers."""

    mesh: Optional[str] = Field(None, description="MeSH ID")
    umls: Optional[str] = Field(None, description="UMLS CUI")
    drugbank: Optional[str] = Field(None, description="DrugBank ID")
    ncbi_gene: Optional[str] = Field(None, description="NCBI Gene ID")
    hgnc: Optional[str] = Field(None, description="HGNC ID")
    omim: Optional[str] = Field(None, description="OMIM ID")
    chembl: Optional[str] = Field(None, description="ChEMBL ID")


class Entity(BaseModel):
    """Biomedical entity."""

    id: str = Field(..., description="Unique entity ID")
    type: EntityType
    name: str = Field(..., description="Canonical name")
    synonyms: Optional[List[str]] = None
    external_ids: Optional[ExternalIds] = None
    mention_count: Optional[int] = Field(None, description="Papers mentioning this entity")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class Evidence(BaseModel):
    """Evidence for a relationship."""

    pmid: str = Field(..., description="PubMed ID")
    sentence: str = Field(..., description="Supporting sentence")
    sentence_index: Optional[int] = None
    extraction_confidence: Annotated[float, Field(ge=0, le=1)]
    publication_date: Optional[str] = None


class Relationship(BaseModel):
    """Relationship between entities."""

    id: str
    type: RelationType
    source_id: str
    target_id: str
    confidence: Annotated[float, Field(ge=0, le=1, description="Aggregated confidence score")]
    evidence_count: Optional[int] = None
    evidence_pmids: Optional[List[str]] = None
    evidence: Optional[List[Evidence]] = None
    has_conflict: Optional[bool] = Field(None, description="Whether sources conflict")
    direction: Optional[str] = None


class Citation(BaseModel):
    """Citation with relevance score."""

    pmid: str
    title: str
    excerpt: Optional[str] = None
    relevance_score: Annotated[float, Field(ge=0, le=1)]
    url: str


class Paper(BaseModel):
    """PubMed paper metadata."""

    pmid: str
    title: str
    abstract: Optional[str] = None
    authors: Optional[List[str]] = None
    journal: Optional[str] = None
    publication_date: Optional[str] = None
    doi: Optional[str] = None
    mesh_terms: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    abstract_hash: str = Field(..., description="SHA-256 hash for idempotency")
    processed: Optional[bool] = None
    entity_count: Optional[int] = None
    relationship_count: Optional[int] = None
    ingested_at: Optional[datetime] = None


# =============================================================================
# Graph Models
# =============================================================================


class GraphNode(BaseModel):
    """Node in graph export."""

    id: str
    label: str
    type: EntityType
    properties: Optional[dict] = None
    x: Optional[float] = None
    y: Optional[float] = None


class GraphEdge(BaseModel):
    """Edge in graph export."""

    id: str
    source: str
    target: str
    type: RelationType
    confidence: float
    evidence_count: Optional[int] = None
    weight: Optional[float] = 1


class GraphMetadata(BaseModel):
    """Metadata for graph export."""

    query: Optional[str] = None
    hops: Optional[int] = None
    node_count: Optional[int] = None
    edge_count: Optional[int] = None
    timestamp: Optional[datetime] = None


class GraphExport(BaseModel):
    """Complete graph export."""

    nodes: List[GraphNode]
    edges: List[GraphEdge]
    metadata: GraphMetadata


# =============================================================================
# Request Models
# =============================================================================


class QueryRequest(BaseModel):
    """Query request parameters."""

    question: Annotated[str, Field(min_length=3, max_length=1000, description="Natural language question")]
    max_hops: Optional[Annotated[int, Field(ge=1, le=5)]] = 3
    entity_types: Optional[List[EntityType]] = None
    relation_types: Optional[List[RelationType]] = None
    min_confidence: Optional[Annotated[float, Field(ge=0, le=1)]] = 0.5
    max_results: Optional[Annotated[int, Field(ge=1, le=100)]] = 20
    include_graph: Optional[bool] = False
    explain_reasoning: Optional[bool] = False


class IngestRequest(BaseModel):
    """Ingestion request parameters."""

    pmids: Optional[List[str]] = Field(None, description="Specific PMIDs to ingest")
    query: Optional[str] = Field(None, description="PubMed search query")
    max_papers: Optional[Annotated[int, Field(ge=1, le=10000)]] = 100
    force: Optional[bool] = Field(False, description="Re-process existing papers")
    callback_url: Optional[str] = Field(None, description="Webhook URL")


# =============================================================================
# Response Models
# =============================================================================


class ReasoningStep(BaseModel):
    """Step in reasoning trace."""

    step: int
    description: str
    cypher_query: Optional[str] = None
    entity_count: Optional[int] = None
    relationship_count: Optional[int] = None
    duration_ms: Optional[float] = None


class QueryMetrics(BaseModel):
    """Query performance metrics."""

    total_duration_ms: float
    graph_traversal_ms: float
    llm_synthesis_ms: float
    tokens_used: int


class QueryResponse(BaseModel):
    """Query response with answer and citations."""

    answer: str = Field(..., description="Synthesized answer with inline citations")
    citations: List[Citation]
    citation_recall: Optional[Annotated[float, Field(ge=0, le=1)]] = None
    confidence: Annotated[float, Field(ge=0, le=1)]
    has_conflicts: Optional[bool] = None
    entity_count: Optional[int] = None
    relationship_count: Optional[int] = None
    reasoning: Optional[List[ReasoningStep]] = None
    graph: Optional[GraphExport] = None
    metrics: QueryMetrics


class IngestResponse(BaseModel):
    """Ingestion response with job ID."""

    job_id: str
    status: IngestionStatus
    paper_count: int
    estimated_seconds: Optional[int] = None
    message: str


class JobProgress(BaseModel):
    """Job progress metrics."""

    total: int
    completed: int
    failed: int
    percentage: float


class JobStatus(BaseModel):
    """Job status response."""

    job_id: str
    status: IngestionStatus
    progress: JobProgress
    message: Optional[str] = None
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class EntitySearchResponse(BaseModel):
    """Entity search response."""

    entities: List[Entity]
    metadata: Optional[dict] = None


class PaperResponse(BaseModel):
    """Paper response with optional extractions."""

    paper: Paper
    entities: Optional[List[Entity]] = None
    relationships: Optional[List[Relationship]] = None


# =============================================================================
# Health Models
# =============================================================================


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str


class ReadinessResponse(BaseModel):
    """Readiness check response."""

    status: str
    checks: dict


# =============================================================================
# Error Models
# =============================================================================


class ErrorResponse(BaseModel):
    """Standard error response."""

    code: str
    message: str
    details: Optional[dict] = None
    request_id: str
