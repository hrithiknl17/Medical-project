"""
Integration Tests with Testcontainers

Tests against real Neo4j, PostgreSQL, and Redis instances.
"""

import pytest
import pytest_asyncio
from testcontainers.neo4j import Neo4jContainer
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer


# Skip integration tests if testcontainers not available
pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def neo4j_container():
    """Start Neo4j container for integration tests."""
    with Neo4jContainer("neo4j:5-community") as container:
        container.with_env("NEO4J_PLUGINS", '["apoc"]')
        yield container


@pytest.fixture(scope="module")
def postgres_container():
    """Start PostgreSQL container for integration tests."""
    with PostgresContainer("postgres:16-alpine") as container:
        yield container


@pytest.fixture(scope="module")
def redis_container():
    """Start Redis container for integration tests."""
    with RedisContainer("redis:7-alpine") as container:
        yield container


@pytest_asyncio.fixture
async def neo4j_driver(neo4j_container):
    """Create Neo4j driver connected to test container."""
    from neo4j import AsyncGraphDatabase
    
    driver = AsyncGraphDatabase.driver(
        neo4j_container.get_connection_url(),
        auth=("neo4j", "test"),
    )
    
    await driver.verify_connectivity()
    yield driver
    await driver.close()


class TestNeo4jIntegration:
    """Integration tests for Neo4j operations."""

    @pytest.mark.asyncio
    async def test_create_and_query_entity(self, neo4j_driver):
        """Test creating and querying an entity."""
        # Create entity
        async with neo4j_driver.session() as session:
            await session.run(
                """
                CREATE (d:Disease {name: $name, created_at: datetime()})
                RETURN d
                """,
                {"name": "Test Disease"},
            )
        
        # Query entity
        async with neo4j_driver.session() as session:
            result = await session.run(
                "MATCH (d:Disease {name: $name}) RETURN d",
                {"name": "Test Disease"},
            )
            records = await result.data()
            
            assert len(records) == 1
            assert records[0]["d"]["name"] == "Test Disease"

    @pytest.mark.asyncio
    async def test_create_relationship(self, neo4j_driver):
        """Test creating a relationship between entities."""
        async with neo4j_driver.session() as session:
            # Create entities and relationship
            await session.run(
                """
                CREATE (drug:Drug {name: 'Test Drug'})
                CREATE (disease:Disease {name: 'Test Disease 2'})
                CREATE (drug)-[:TREATS {confidence: 0.9}]->(disease)
                """
            )
            
            # Query relationship
            result = await session.run(
                """
                MATCH (drug:Drug)-[r:TREATS]->(disease:Disease)
                WHERE drug.name = 'Test Drug'
                RETURN drug.name as drug, disease.name as disease, r.confidence as conf
                """
            )
            records = await result.data()
            
            assert len(records) == 1
            assert records[0]["drug"] == "Test Drug"
            assert records[0]["conf"] == 0.9

    @pytest.mark.asyncio
    async def test_multi_hop_traversal(self, neo4j_driver):
        """Test multi-hop graph traversal."""
        async with neo4j_driver.session() as session:
            # Create test graph
            await session.run(
                """
                CREATE (drug:Drug {name: 'Drug A'})
                CREATE (disease:Disease {name: 'Disease A'})
                CREATE (gene:Gene {name: 'Gene A'})
                CREATE (drug)-[:TREATS]->(disease)
                CREATE (gene)-[:ASSOCIATES_WITH]->(disease)
                """
            )
            
            # 2-hop query: Drug -> Disease <- Gene
            result = await session.run(
                """
                MATCH path = (drug:Drug {name: 'Drug A'})-[:TREATS]->(disease)<-[:ASSOCIATES_WITH]-(gene:Gene)
                RETURN drug.name as drug, disease.name as disease, gene.name as gene
                """
            )
            records = await result.data()
            
            assert len(records) == 1
            assert records[0]["gene"] == "Gene A"


class TestPostgresIntegration:
    """Integration tests for PostgreSQL operations."""

    @pytest.mark.asyncio
    async def test_session_creation(self, postgres_container):
        """Test creating a query session."""
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        
        # Create engine
        engine = create_async_engine(
            postgres_container.get_connection_url().replace("postgresql://", "postgresql+asyncpg://"),
        )
        
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        
        async with engine.begin() as conn:
            await conn.run_sync(lambda c: c.execute(
                "CREATE TABLE IF NOT EXISTS test_sessions (id SERIAL PRIMARY KEY, query TEXT)"
            ))
        
        async with async_session() as session:
            await session.execute(
                "INSERT INTO test_sessions (query) VALUES ($1)",
                ["What drugs treat cancer?"],
            )
            await session.commit()
        
        await engine.dispose()


class TestRedisIntegration:
    """Integration tests for Redis operations."""

    @pytest.mark.asyncio
    async def test_job_status_tracking(self, redis_container):
        """Test job status tracking in Redis."""
        import redis.asyncio as redis
        
        client = redis.from_url(
            f"redis://{redis_container.get_container_host_ip()}:{redis_container.get_exposed_port(6379)}",
        )
        
        # Set job status
        await client.set("job:test-123:status", "processing")
        await client.set("job:test-123:total", "100")
        await client.set("job:test-123:completed", "50")
        
        # Get job status
        status = await client.get("job:test-123:status")
        total = await client.get("job:test-123:total")
        completed = await client.get("job:test-123:completed")
        
        assert status == "processing"
        assert total == "100"
        assert completed == "50"
        
        await client.close()

    @pytest.mark.asyncio
    async def test_rate_limiting(self, redis_container):
        """Test rate limiting with Redis."""
        import redis.asyncio as redis
        
        client = redis.from_url(
            f"redis://{redis_container.get_container_host_ip()}:{redis_container.get_exposed_port(6379)}",
        )
        
        # Simulate 5 requests
        key = "ratelimit:test-ip"
        for _ in range(5):
            await client.incr(key)
        
        count = await client.get(key)
        assert int(count) == 5
        
        await client.close()
