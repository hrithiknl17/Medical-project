"""
Medical Knowledge Graph - Python Type Definitions

Pydantic models that mirror the TypeScript types for the Python backend.
These are used by the FastAPI application and workers.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import NewType

from pydantic import BaseModel, Field

# =============================================================================
# Branded Types (using NewType for type safety)
# =============================================================================

PMID = NewType("PMID", str)
EntityId = NewType("EntityId", str)
UserId = NewType("UserId", str)
JobId = NewType("JobId", str)


# =============================================================================
# Entity Types
# =============================================================================


class EntityType(str, Enum):
    """Entity categories in the medical knowledge graph."""

    DISEASE = "Disease"
    DRUG = "Drug"
    GENE = "Gene"


class ExternalIds(BaseModel):
    """External database identifiers for entities."""

    mesh: str | None = Field(None, description="MeSH ID")
    umls: str | None = Field(None, description="UMLS CUI")
    drugbank: str | None = Field(None, description="DrugBank ID")
    ncbi_gene: str | None = Field(None, description="NCBI Gene ID")
    hgnc: str | None = Field(None, description="HGNC ID")
    omim: str | None = Field(None, description="OMIM ID")
    chembl: str | None = Field(None, description="ChEMBL ID")


class BaseEntity(BaseModel):
    """Base interface for all entities in the knowledge graph."""

    id: EntityId
    type: EntityType
    name: str
    synonyms: list[str] = Field(default_factory=list)
    external_ids: ExternalIds = Field(default_factory=ExternalIds)
    created_at: datetime
    updated_at: datetime
    mention_count: int = 0


class Disease(BaseEntity):
    """Disease entity with specific properties."""

    type: EntityType = EntityType.DISEASE
    icd10_code: str | None = None
    categories: list[str] = Field(default_factory=list)


class Drug(BaseEntity):
    """Drug entity with specific properties."""

    type: EntityType = EntityType.DRUG
    categories: list[str] = Field(default_factory=list)
    approval_status: str | None = None  # approved, investigational, withdrawn
    mechanism: str | None = None


class Gene(BaseEntity):
    """Gene entity with specific properties."""

    type: EntityType = EntityType.GENE
    symbol: str
    chromosome: str | None = None
    description: str | None = None


# Union type for entities
Entity = Disease | Drug | Gene


# =============================================================================
# Relationship Types
# =============================================================================


class RelationType(str, Enum):
    """Types of relationships between entities."""

    TREATS = "TREATS"
    ASSOCIATES_WITH = "ASSOCIATES_WITH"
    TARGETS = "TARGETS"
    INTERACTS_WITH = "INTERACTS_WITH"
    REGULATES = "REGULATES"
    CAUSES = "CAUSES"


class Evidence(BaseModel):
    """Evidence for a relationship from a specific paper."""

    pmid: PMID
    sentence: str
    sentence_index: int = 0
    extraction_confidence: float = Field(ge=0.0, le=1.0)
    publication_date: datetime | None = None


class Relationship(BaseModel):
    """Relationship between two entities in the knowledge graph."""

    id: str
    type: RelationType
    source_id: EntityId
    target_id: EntityId
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_count: int = 0
    evidence_pmids: list[PMID] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    has_conflict: bool = False
    direction: str | None = None  # positive, negative, neutral
    first_observed: datetime
    last_observed: datetime


# =============================================================================
# Citation Types
# =============================================================================


class Paper(BaseModel):
    """Paper/publication metadata."""

    pmid: PMID
    title: str
    abstract: str
    authors: list[str] = Field(default_factory=list)
    journal: str
    publication_date: datetime
    doi: str | None = None
    mesh_terms: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    abstract_hash: str
    processed: bool = False
    entity_count: int = 0
    relationship_count: int = 0
    ingested_at: datetime


class Citation(BaseModel):
    """Citation in an answer with context."""

    pmid: PMID
    title: str
    excerpt: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    url: str


# =============================================================================
# Graph Export Types
# =============================================================================


class GraphNode(BaseModel):
    """Node representation for graph visualization."""

    id: str
    label: str
    type: EntityType
    properties: dict = Field(default_factory=dict)
    x: float | None = None
    y: float | None = None


class GraphEdge(BaseModel):
    """Edge representation for graph visualization."""

    id: str
    source: str
    target: str
    type: RelationType
    confidence: float
    evidence_count: int
    weight: float = 1.0


class GraphMetadata(BaseModel):
    """Metadata about graph export."""

    query: str
    hops: int
    timestamp: datetime
    node_count: int
    edge_count: int


class GraphExport(BaseModel):
    """Subgraph export for visualization."""

    nodes: list[GraphNode]
    edges: list[GraphEdge]
    metadata: GraphMetadata


# =============================================================================
# NER Extraction Types (for Claude responses)
# =============================================================================


class ExtractedEntity(BaseModel):
    """Entity extracted by NER."""

    name: str
    type: EntityType
    start_char: int | None = None
    end_char: int | None = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.9)
    synonyms: list[str] = Field(default_factory=list)
    external_ids: ExternalIds = Field(default_factory=ExternalIds)


class ExtractedRelationship(BaseModel):
    """Relationship extracted from text."""

    source_name: str
    source_type: EntityType
    relation_type: RelationType
    target_name: str
    target_type: EntityType
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_sentence: str


class ExtractionResult(BaseModel):
    """Complete extraction result from a paper."""

    pmid: PMID
    entities: list[ExtractedEntity]
    relationships: list[ExtractedRelationship]
    extraction_time_ms: float
    model_used: str
