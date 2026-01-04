"""
Pytest Configuration and Fixtures

Shared fixtures for unit and integration tests.
"""

import asyncio
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def mock_neo4j():
    """Mock Neo4j connection for unit tests."""
    mock = AsyncMock()
    mock.execute_read = AsyncMock(return_value=[])
    mock.execute_write = AsyncMock(return_value=[])
    mock.verify_connectivity = AsyncMock()
    mock.close = AsyncMock()
    return mock


@pytest_asyncio.fixture
async def mock_redis():
    """Mock Redis client for unit tests."""
    mock = AsyncMock()
    mock.get = AsyncMock(return_value=None)
    mock.set = AsyncMock()
    mock.delete = AsyncMock()
    mock.incr = AsyncMock(return_value=1)
    mock.ping = AsyncMock(return_value=True)
    mock.close = AsyncMock()
    return mock


@pytest_asyncio.fixture
async def mock_llm_service():
    """Mock LLM service for unit tests."""
    mock = AsyncMock()
    
    mock.extract_entities_from_question = AsyncMock(
        return_value=[
            {"name": "breast cancer", "type": "Disease"},
            {"name": "metformin", "type": "Drug"},
        ]
    )
    
    mock.extract_entities_from_abstract = AsyncMock(
        return_value={
            "entities": [
                {"name": "BRCA1", "type": "Gene", "confidence": 0.95},
            ],
            "relationships": [
                {
                    "source": "BRCA1",
                    "source_type": "Gene",
                    "target": "breast cancer",
                    "target_type": "Disease",
                    "relation": "ASSOCIATES_WITH",
                    "confidence": 0.9,
                },
            ],
        }
    )
    
    mock.synthesize_answer = AsyncMock(
        return_value={
            "answer": "Based on the evidence, BRCA1 mutations are associated with breast cancer [PMID: 12345678].",
            "confidence": 0.85,
            "has_conflicts": False,
            "tokens_used": 500,
        }
    )
    
    return mock


@pytest_asyncio.fixture
async def mock_pubmed_client():
    """Mock PubMed client for unit tests."""
    mock = AsyncMock()
    
    mock.search = AsyncMock(
        return_value={
            "pmids": ["12345678", "23456789"],
            "count": 2,
        }
    )
    
    mock.fetch_abstracts = AsyncMock(
        return_value=[
            {
                "pmid": "12345678",
                "title": "Test Paper on Breast Cancer",
                "abstract": "This study investigates BRCA1 mutations in breast cancer patients.",
                "authors": ["Smith J", "Doe A"],
                "journal": "Cancer Research",
                "publication_date": "2024-01-01",
                "abstract_hash": "abc123",
            },
        ]
    )
    
    return mock


@pytest_asyncio.fixture
async def test_client() -> AsyncGenerator[AsyncClient, None]:
    """Create test client for API tests."""
    from src.main import app
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


# Sample data fixtures
@pytest.fixture
def sample_entities():
    """Sample entity data for tests."""
    return [
        {"name": "Breast Cancer", "type": "Disease"},
        {"name": "BRCA1", "type": "Gene"},
        {"name": "Tamoxifen", "type": "Drug"},
    ]


@pytest.fixture
def sample_relationships():
    """Sample relationship data for tests."""
    return [
        {
            "source": "BRCA1",
            "source_type": "Gene",
            "target": "Breast Cancer",
            "target_type": "Disease",
            "type": "ASSOCIATES_WITH",
            "confidence": 0.95,
        },
        {
            "source": "Tamoxifen",
            "source_type": "Drug",
            "target": "Breast Cancer",
            "target_type": "Disease",
            "type": "TREATS",
            "confidence": 0.92,
        },
    ]


@pytest.fixture
def sample_paper():
    """Sample paper data for tests."""
    return {
        "pmid": "12345678",
        "title": "BRCA1 Mutations in Breast Cancer",
        "abstract": "We investigated the role of BRCA1 mutations in hereditary breast cancer. Tamoxifen treatment was evaluated in BRCA1 carriers.",
        "authors": ["Smith J", "Jones M", "Williams K"],
        "journal": "Journal of Clinical Oncology",
        "publication_date": "2024-01-15",
        "mesh_terms": ["Breast Neoplasms", "BRCA1 Gene", "Tamoxifen"],
    }
