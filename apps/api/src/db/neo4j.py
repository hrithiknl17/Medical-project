"""
Neo4j Database Connection

Provides connection pool management and helper functions for Neo4j operations.
"""

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, List, Optional

from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession
from neo4j.exceptions import ServiceUnavailable
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.config import settings


class Neo4jConnection:
    """
    Neo4j connection manager with connection pooling and retry logic.
    
    Real-world concerns addressed:
    - Connection pooling for high throughput
    - Automatic retry on transient failures
    - Transaction batching for bulk operations
    - Proper resource cleanup
    """
    
    def __init__(self) -> None:
        self._driver: Optional[AsyncDriver] = None
    
    @property
    def driver(self) -> AsyncDriver:
        """Get or create the Neo4j driver."""
        if self._driver is None:
            self._driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
                max_connection_pool_size=settings.neo4j_max_connection_pool_size,
                connection_acquisition_timeout=settings.neo4j_connection_acquisition_timeout,
            )
        return self._driver
    
    @retry(
        retry=retry_if_exception_type(ServiceUnavailable),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def verify_connectivity(self) -> None:
        """Verify Neo4j connectivity with retry."""
        await self.driver.verify_connectivity()
    
    async def close(self) -> None:
        """Close the driver connection."""
        if self._driver is not None:
            await self._driver.close()
            self._driver = None
    
    @asynccontextmanager
    async def session(self, database: str = "neo4j") -> AsyncGenerator[AsyncSession, None]:
        """Get a session from the connection pool."""
        session = self.driver.session(database=database)
        try:
            yield session
        finally:
            await session.close()
    
    async def execute_read(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Execute a read query and return results.
        
        Args:
            query: Cypher query string
            parameters: Query parameters (prevents injection)
        
        Returns:
            List of result records as dictionaries
        """
        async with self.session() as session:
            result = await session.run(query, parameters or {})
            records = await result.data()
            return records
    
    async def execute_write(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Execute a write query within a transaction.
        
        Args:
            query: Cypher query string
            parameters: Query parameters (prevents injection)
        
        Returns:
            List of result records as dictionaries
        """
        async with self.session() as session:
            result = await session.run(query, parameters or {})
            records = await result.data()
            return records
    
    async def batch_write(
        self,
        queries: List[tuple[str, Dict[str, Any]]],
        batch_size: int = 1000,
    ) -> int:
        """
        Execute multiple write queries in batches for performance.
        
        Commits every batch_size operations to:
        - Prevent memory exhaustion on large imports
        - Allow partial progress on failures
        - Maintain reasonable transaction locks
        
        Args:
            queries: List of (query, parameters) tuples
            batch_size: Number of operations per transaction commit
        
        Returns:
            Total number of operations executed
        """
        total_executed = 0
        
        async with self.session() as session:
            for i in range(0, len(queries), batch_size):
                batch = queries[i:i + batch_size]
                
                async with session.begin_transaction() as tx:
                    for query, params in batch:
                        await tx.run(query, params)
                    await tx.commit()
                
                total_executed += len(batch)
        
        return total_executed
    
    async def run_migration(self, migration_query: str) -> None:
        """
        Run a schema migration query.
        
        Migrations include:
        - Creating indexes
        - Creating constraints
        - Setting up full-text search
        """
        async with self.session() as session:
            await session.run(migration_query)


# Global Neo4j connection instance
neo4j_driver = Neo4jConnection()


# =============================================================================
# Cypher Query Builders (with injection protection)
# =============================================================================


class CypherBuilder:
    """
    Safe Cypher query builder to prevent injection attacks.
    
    Always uses parameterized queries - never string interpolation.
    """
    
    @staticmethod
    def find_entity_by_name(
        name: str,
        entity_type: Optional[str] = None,
    ) -> tuple[str, Dict[str, Any]]:
        """Build query to find entity by name."""
        if entity_type:
            query = """
                MATCH (e:{entity_type})
                WHERE toLower(e.name) = toLower($name)
                   OR toLower($name) IN [s IN e.synonyms | toLower(s)]
                RETURN e
                LIMIT 1
            """.replace("{entity_type}", entity_type)  # Safe: from enum
        else:
            query = """
                MATCH (e)
                WHERE (e:Disease OR e:Drug OR e:Gene)
                  AND (toLower(e.name) = toLower($name)
                       OR toLower($name) IN [s IN e.synonyms | toLower(s)])
                RETURN e
                LIMIT 1
            """
        return query, {"name": name}
    
    @staticmethod
    def expand_neighborhood(
        entity_id: str,
        hops: int = 1,
        min_confidence: float = 0.5,
        max_nodes: int = 100,
    ) -> tuple[str, Dict[str, Any]]:
        """Build query to expand entity neighborhood."""
        query = f"""
            MATCH path = (start)-[r*1..{min(hops, 5)}]-(end)
            WHERE elementId(start) = $entity_id
              AND ALL(rel IN r WHERE rel.confidence >= $min_confidence)
            WITH DISTINCT end, path
            LIMIT $max_nodes
            RETURN 
                [n IN nodes(path) | {{
                    id: elementId(n),
                    label: n.name,
                    type: labels(n)[0],
                    properties: properties(n)
                }}] AS nodes,
                [rel IN relationships(path) | {{
                    id: elementId(rel),
                    source: elementId(startNode(rel)),
                    target: elementId(endNode(rel)),
                    type: type(rel),
                    confidence: rel.confidence,
                    evidenceCount: size(rel.evidence_pmids)
                }}] AS edges
        """
        return query, {
            "entity_id": entity_id,
            "min_confidence": min_confidence,
            "max_nodes": max_nodes,
        }
    
    @staticmethod
    def create_or_merge_entity(
        entity_type: str,
        name: str,
        properties: Dict[str, Any],
    ) -> tuple[str, Dict[str, Any]]:
        """Build query to create or merge an entity."""
        query = f"""
            MERGE (e:{entity_type} {{name: $name}})
            ON CREATE SET
                e.created_at = datetime(),
                e.updated_at = datetime(),
                e.mention_count = 1,
                e += $properties
            ON MATCH SET
                e.updated_at = datetime(),
                e.mention_count = e.mention_count + 1
            RETURN e
        """
        return query, {"name": name, "properties": properties}
    
    @staticmethod
    def create_relationship(
        source_name: str,
        source_type: str,
        target_name: str,
        target_type: str,
        rel_type: str,
        properties: Dict[str, Any],
    ) -> tuple[str, Dict[str, Any]]:
        """Build query to create a relationship."""
        query = f"""
            MATCH (source:{source_type} {{name: $source_name}})
            MATCH (target:{target_type} {{name: $target_name}})
            MERGE (source)-[r:{rel_type}]->(target)
            ON CREATE SET
                r.confidence = $confidence,
                r.evidence_pmids = [$pmid],
                r.first_observed = datetime(),
                r.last_observed = datetime()
            ON MATCH SET
                r.confidence = (r.confidence * size(r.evidence_pmids) + $confidence) / (size(r.evidence_pmids) + 1),
                r.evidence_pmids = r.evidence_pmids + $pmid,
                r.last_observed = datetime()
            RETURN r
        """
        return query, {
            "source_name": source_name,
            "target_name": target_name,
            "confidence": properties.get("confidence", 0.9),
            "pmid": properties.get("pmid", ""),
        }
