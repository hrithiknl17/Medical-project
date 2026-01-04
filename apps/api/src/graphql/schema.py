"""
GraphQL Schema and Subscriptions

Real-time updates for ingestion progress via GraphQL subscriptions.
Uses Strawberry GraphQL with FastAPI integration.
"""

import asyncio
from datetime import datetime
from typing import AsyncGenerator, List, Optional

import strawberry
from strawberry.fastapi import GraphQLRouter

from src.db import redis_client


# =============================================================================
# Enums
# =============================================================================


@strawberry.enum
class EntityType:
    DISEASE = "Disease"
    DRUG = "Drug"
    GENE = "Gene"


@strawberry.enum
class RelationType:
    TREATS = "TREATS"
    ASSOCIATES_WITH = "ASSOCIATES_WITH"
    TARGETS = "TARGETS"
    INTERACTS_WITH = "INTERACTS_WITH"
    REGULATES = "REGULATES"
    CAUSES = "CAUSES"


@strawberry.enum
class IngestionStatus:
    PENDING = "pending"
    FETCHING = "fetching"
    EXTRACTING = "extracting"
    WRITING = "writing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


# =============================================================================
# Types
# =============================================================================


@strawberry.type
class Entity:
    """Biomedical entity in the knowledge graph."""

    id: str
    type: EntityType
    name: str
    synonyms: List[str]
    mention_count: int


@strawberry.type
class Relationship:
    """Relationship between entities."""

    id: str
    type: RelationType
    source_id: str
    target_id: str
    confidence: float
    evidence_count: int


@strawberry.type
class LatestExtraction:
    """Latest entity or relationship extracted."""

    entity_name: Optional[str] = None
    entity_type: Optional[EntityType] = None
    relationship_type: Optional[RelationType] = None
    source_name: Optional[str] = None
    target_name: Optional[str] = None


@strawberry.type
class IngestionProgress:
    """Real-time ingestion progress update."""

    job_id: str
    status: IngestionStatus
    current_pmid: Optional[str]
    progress_percentage: float
    completed: int
    failed: int
    total: int
    latest_extraction: Optional[LatestExtraction]
    message: str
    timestamp: datetime


@strawberry.type
class JobSummary:
    """Summary of an ingestion job."""

    job_id: str
    status: IngestionStatus
    total: int
    completed: int
    failed: int
    entities_created: int
    relationships_created: int
    created_at: datetime
    completed_at: Optional[datetime]


# =============================================================================
# Queries
# =============================================================================


@strawberry.type
class Query:
    """Root query type."""

    @strawberry.field
    async def job(self, job_id: str) -> Optional[JobSummary]:
        """Get job summary by ID."""
        status = await redis_client.get(f"job:{job_id}:status")
        if not status:
            return None

        total = int(await redis_client.get(f"job:{job_id}:total") or 0)
        completed = int(await redis_client.get(f"job:{job_id}:completed") or 0)
        failed = int(await redis_client.get(f"job:{job_id}:failed") or 0)

        return JobSummary(
            job_id=job_id,
            status=IngestionStatus(status),
            total=total,
            completed=completed,
            failed=failed,
            entities_created=0,  # Would fetch from DB
            relationships_created=0,
            created_at=datetime.now(),  # Would fetch from DB
            completed_at=None,
        )

    @strawberry.field
    async def active_jobs(self) -> List[JobSummary]:
        """Get all active ingestion jobs."""
        # In production, would query from database
        return []


# =============================================================================
# Subscriptions
# =============================================================================


@strawberry.type
class Subscription:
    """GraphQL subscriptions for real-time updates."""

    @strawberry.subscription
    async def ingestion_progress(
        self,
        job_id: str,
    ) -> AsyncGenerator[IngestionProgress, None]:
        """
        Subscribe to real-time ingestion progress.

        Receives updates as papers are processed:
        - Current PMID being processed
        - Progress percentage
        - Latest extracted entity/relationship
        - Error messages

        Example subscription:
        ```graphql
        subscription {
          ingestionProgress(jobId: "abc123") {
            jobId
            status
            progressPercentage
            completed
            total
            latestExtraction {
              entityName
              entityType
            }
            message
          }
        }
        ```
        """
        pubsub = redis_client.client.pubsub()
        channel = f"ingestion:{job_id}:progress"

        try:
            await pubsub.subscribe(channel)

            # Send initial status
            status = await redis_client.get(f"job:{job_id}:status")
            total = int(await redis_client.get(f"job:{job_id}:total") or 0)
            completed = int(await redis_client.get(f"job:{job_id}:completed") or 0)
            failed = int(await redis_client.get(f"job:{job_id}:failed") or 0)

            yield IngestionProgress(
                job_id=job_id,
                status=IngestionStatus(status or "pending"),
                current_pmid=None,
                progress_percentage=(completed + failed) / max(total, 1) * 100,
                completed=completed,
                failed=failed,
                total=total,
                latest_extraction=None,
                message="Subscribed to progress updates",
                timestamp=datetime.now(),
            )

            # Listen for updates
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=30.0,
                )

                if message and message["type"] == "message":
                    import json

                    data = json.loads(message["data"])

                    # Parse latest extraction if present
                    latest = None
                    if "latest_entity" in data:
                        latest = LatestExtraction(
                            entity_name=data["latest_entity"].get("name"),
                            entity_type=EntityType(
                                data["latest_entity"].get("type", "Disease")
                            ),
                        )

                    yield IngestionProgress(
                        job_id=job_id,
                        status=IngestionStatus(data.get("status", "extracting")),
                        current_pmid=data.get("current_pmid"),
                        progress_percentage=data.get("percentage", 0),
                        completed=data.get("completed", 0),
                        failed=data.get("failed", 0),
                        total=data.get("total", 0),
                        latest_extraction=latest,
                        message=data.get("message", "Processing..."),
                        timestamp=datetime.now(),
                    )

                # Check if job is complete
                current_status = await redis_client.get(f"job:{job_id}:status")
                if current_status in ["completed", "failed", "partial"]:
                    yield IngestionProgress(
                        job_id=job_id,
                        status=IngestionStatus(current_status),
                        current_pmid=None,
                        progress_percentage=100,
                        completed=int(
                            await redis_client.get(f"job:{job_id}:completed") or 0
                        ),
                        failed=int(await redis_client.get(f"job:{job_id}:failed") or 0),
                        total=int(await redis_client.get(f"job:{job_id}:total") or 0),
                        latest_extraction=None,
                        message=f"Job {current_status}",
                        timestamp=datetime.now(),
                    )
                    break

                await asyncio.sleep(0.5)

        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    @strawberry.subscription
    async def entity_updates(
        self,
        entity_type: Optional[EntityType] = None,
    ) -> AsyncGenerator[Entity, None]:
        """
        Subscribe to new entity discoveries.

        Useful for live dashboards showing new entities
        as they are extracted from papers.
        """
        pubsub = redis_client.client.pubsub()
        channel = "entities:new"

        try:
            await pubsub.subscribe(channel)

            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=60.0,
                )

                if message and message["type"] == "message":
                    import json

                    data = json.loads(message["data"])

                    # Filter by type if specified
                    if entity_type and data.get("type") != entity_type.value:
                        continue

                    yield Entity(
                        id=data.get("id", ""),
                        type=EntityType(data.get("type", "Disease")),
                        name=data.get("name", ""),
                        synonyms=data.get("synonyms", []),
                        mention_count=data.get("mention_count", 1),
                    )

                await asyncio.sleep(0.1)

        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()


# =============================================================================
# Schema
# =============================================================================

schema = strawberry.Schema(
    query=Query,
    subscription=Subscription,
)

# Create GraphQL router for FastAPI
graphql_router = GraphQLRouter(
    schema,
    path="/graphql",
    subscription_protocols=["graphql-ws", "graphql-transport-ws"],
)
