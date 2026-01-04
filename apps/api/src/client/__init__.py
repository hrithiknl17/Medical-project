"""Client module exports."""

from src.client.client import MedGraphClient
from src.client.models import (
    Citation,
    Entity,
    EntitySearchResponse,
    EntityType,
    ErrorResponse,
    Evidence,
    ExternalIds,
    GraphEdge,
    GraphExport,
    GraphMetadata,
    GraphNode,
    HealthResponse,
    IngestRequest,
    IngestResponse,
    IngestionStatus,
    JobProgress,
    JobStatus,
    Paper,
    PaperResponse,
    QueryMetrics,
    QueryRequest,
    QueryResponse,
    ReadinessResponse,
    ReasoningStep,
    Relationship,
    RelationType,
)

__all__ = [
    # Client
    "MedGraphClient",
    # Enums
    "EntityType",
    "RelationType",
    "IngestionStatus",
    # Entity models
    "ExternalIds",
    "Entity",
    "Evidence",
    "Relationship",
    "Citation",
    "Paper",
    # Graph models
    "GraphNode",
    "GraphEdge",
    "GraphMetadata",
    "GraphExport",
    # Request models
    "QueryRequest",
    "IngestRequest",
    # Response models
    "ReasoningStep",
    "QueryMetrics",
    "QueryResponse",
    "IngestResponse",
    "JobProgress",
    "JobStatus",
    "EntitySearchResponse",
    "PaperResponse",
    "HealthResponse",
    "ReadinessResponse",
    "ErrorResponse",
]
