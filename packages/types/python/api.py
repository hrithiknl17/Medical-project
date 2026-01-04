"""
Medical Knowledge Graph - Python API Type Definitions

Pydantic models for API requests and responses.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from .entities import (
    Citation,
    Entity,
    EntityType,
    GraphExport,
    JobId,
    Paper,
    PMID,
    Relationship,
    RelationType,
    UserId,
)


# =============================================================================
# Common Types
# =============================================================================


class PaginationParams(BaseModel):
    """Pagination parameters for cursor-based pagination."""

    cursor: str | None = None
    limit: int = Field(default=50, ge=1, le=100)


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""

    items: list = Field(default_factory=list)
    next_cursor: str | None = None
    total_count: int | None = None
    has_more: bool = False


class ErrorResponse(BaseModel):
    """Standard error response."""

    code: str
    message: str
    details: dict | None = None
    request_id: str


# =============================================================================
# Ingestion API
# =============================================================================


class IngestionStatus(str, Enum):
    """Status of an ingestion job."""

    PENDING = "pending"
    FETCHING = "fetching"
    EXTRACTING = "extracting"
    WRITING = "writing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class IngestRequest(BaseModel):
    """Request to trigger PubMed ingestion."""

    pmids: list[str] | None = Field(None, description="List of PubMed IDs")
    query: str | None = Field(None, description="Search query for PubMed")
    max_papers: int | None = Field(100, ge=1, le=10000, description="Max papers to fetch")
    force: bool = Field(False, description="Re-process already ingested papers")
    callback_url: str | None = None


class IngestResponse(BaseModel):
    """Response from ingestion request."""

    job_id: JobId
    status: IngestionStatus
    paper_count: int
    estimated_seconds: int | None = None
    message: str


class JobProgress(BaseModel):
    """Progress metrics for a job."""

    total: int
    completed: int
    failed: int
    percentage: float = Field(ge=0.0, le=100.0)


class JobPaperStats(BaseModel):
    """Paper processing statistics."""

    fetched: int = 0
    extracted: int = 0
    written: int = 0
    skipped: int = 0
    failed: int = 0


class JobEntityStats(BaseModel):
    """Entity/relationship creation statistics."""

    entities_created: int = 0
    relationships_created: int = 0
    entities_updated: int = 0


class JobError(BaseModel):
    """Error detail for a specific paper."""

    pmid: str
    error: str
    stage: str


class JobStatus(BaseModel):
    """Detailed job status."""

    job_id: JobId
    status: IngestionStatus
    progress: JobProgress
    papers: JobPaperStats
    stats: JobEntityStats
    errors: list[JobError] = Field(default_factory=list)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


# =============================================================================
# Query API
# =============================================================================


class QueryRequest(BaseModel):
    """Request for natural language query."""

    question: str = Field(..., min_length=3, max_length=1000)
    max_hops: int = Field(default=3, ge=1, le=5)
    entity_types: list[EntityType] | None = None
    relation_types: list[RelationType] | None = None
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    max_results: int = Field(default=20, ge=1, le=100)
    include_graph: bool = False
    explain_reasoning: bool = False


class ReasoningStep(BaseModel):
    """Reasoning step in the answer."""

    step: int
    description: str
    cypher_query: str | None = None
    entity_count: int = 0
    relationship_count: int = 0
    duration_ms: float


class QueryMetrics(BaseModel):
    """Query performance metrics."""

    total_duration_ms: float
    graph_traversal_ms: float
    llm_synthesis_ms: float
    tokens_used: int


class QueryResponse(BaseModel):
    """Response from natural language query."""

    answer: str
    citations: list[Citation]
    citation_recall: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    has_conflicts: bool = False
    entity_count: int = 0
    relationship_count: int = 0
    reasoning: list[ReasoningStep] | None = None
    graph: GraphExport | None = None
    metrics: QueryMetrics


# =============================================================================
# Graph API
# =============================================================================


class GraphRequest(BaseModel):
    """Request for graph export."""

    entity_ids: list[str] | None = None
    entity_names: list[str] | None = None
    hops: int = Field(default=1, ge=0, le=5)
    entity_types: list[EntityType] | None = None
    relation_types: list[RelationType] | None = None
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    max_nodes: int = Field(default=100, ge=1, le=1000)
    layout: str = Field(default="force", pattern="^(force|hierarchical|radial)$")


class EntitySearchRequest(BaseModel):
    """Request for entity search."""

    query: str = Field(..., min_length=1, max_length=500)
    entity_types: list[EntityType] | None = None
    limit: int = Field(default=20, ge=1, le=100)


class EntitySearchMetadata(BaseModel):
    """Metadata for entity search."""

    query: str
    total_matches: int
    duration_ms: float


class EntitySearchResponse(BaseModel):
    """Entity search results."""

    entities: list[Entity]
    metadata: EntitySearchMetadata


# =============================================================================
# Paper API
# =============================================================================


class PaperRequest(BaseModel):
    """Request for paper details."""

    include_entities: bool = False
    include_relationships: bool = False


class PaperResponse(BaseModel):
    """Response with paper details."""

    paper: Paper
    entities: list[Entity] | None = None
    relationships: list[Relationship] | None = None


# =============================================================================
# GraphQL Subscription Types
# =============================================================================


class LatestEntity(BaseModel):
    """Latest entity in progress event."""

    name: str
    type: EntityType


class LatestRelationship(BaseModel):
    """Latest relationship in progress event."""

    source: str
    type: RelationType
    target: str


class IngestionProgressEvent(BaseModel):
    """Real-time ingestion progress update."""

    job_id: JobId
    status: IngestionStatus
    current_pmid: str | None = None
    progress: float = Field(ge=0.0, le=100.0)
    completed: int = 0
    total: int = 0
    latest_entity: LatestEntity | None = None
    latest_relationship: LatestRelationship | None = None
    message: str
    timestamp: datetime


# =============================================================================
# Authentication Types
# =============================================================================


class User(BaseModel):
    """User information."""

    id: UserId
    email: str
    name: str
    created_at: datetime
    query_count: int = 0
    job_count: int = 0


class Session(BaseModel):
    """Session information."""

    id: str
    user_id: UserId
    query: str
    created_at: datetime


class AuthToken(BaseModel):
    """Authentication token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str | None = None
