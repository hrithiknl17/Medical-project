"""
Python API Client

Type-safe client for the Medical Knowledge Graph API.
"""

from typing import List, Optional

import httpx

from src.client.models import (
    EntitySearchResponse,
    GraphExport,
    IngestRequest,
    IngestResponse,
    JobStatus,
    PaperResponse,
    QueryRequest,
    QueryResponse,
)


class MedGraphClient:
    """
    Async Python client for the Medical Knowledge Graph API.
    
    Usage:
        async with MedGraphClient("http://localhost:8000") as client:
            response = await client.query("What drugs treat breast cancer?")
            print(response.answer)
    """
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: Optional[str] = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self) -> "MedGraphClient":
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            headers=self._headers(),
        )
        return self
    
    async def __aexit__(self, *args) -> None:
        if self._client:
            await self._client.aclose()
    
    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers
    
    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("Client not initialized. Use async with context.")
        return self._client
    
    async def query(
        self,
        question: str,
        max_hops: int = 3,
        include_graph: bool = False,
        explain_reasoning: bool = False,
    ) -> QueryResponse:
        """Query the knowledge graph with natural language."""
        request = QueryRequest(
            question=question,
            max_hops=max_hops,
            include_graph=include_graph,
            explain_reasoning=explain_reasoning,
        )
        
        response = await self.client.post("/query", json=request.model_dump())
        response.raise_for_status()
        return QueryResponse.model_validate(response.json())
    
    async def ingest(
        self,
        pmids: Optional[List[str]] = None,
        query: Optional[str] = None,
        max_papers: int = 100,
        force: bool = False,
    ) -> IngestResponse:
        """Trigger paper ingestion."""
        request = IngestRequest(
            pmids=pmids,
            query=query,
            max_papers=max_papers,
            force=force,
        )
        
        response = await self.client.post("/ingest", json=request.model_dump())
        response.raise_for_status()
        return IngestResponse.model_validate(response.json())
    
    async def get_job_status(self, job_id: str) -> JobStatus:
        """Get ingestion job status."""
        response = await self.client.get(f"/ingest/{job_id}")
        response.raise_for_status()
        return JobStatus.model_validate(response.json())
    
    async def get_graph(
        self,
        entity_names: Optional[List[str]] = None,
        hops: int = 1,
        min_confidence: float = 0.5,
        max_nodes: int = 100,
    ) -> GraphExport:
        """Export subgraph for visualization."""
        params = {
            "hops": hops,
            "min_confidence": min_confidence,
            "max_nodes": max_nodes,
        }
        if entity_names:
            params["entity_names"] = ",".join(entity_names)
        
        response = await self.client.get("/graph", params=params)
        response.raise_for_status()
        return GraphExport.model_validate(response.json())
    
    async def search_entities(
        self,
        query: str,
        limit: int = 20,
    ) -> EntitySearchResponse:
        """Search for entities by name."""
        response = await self.client.get(
            "/graph/entities/search",
            params={"query": query, "limit": limit},
        )
        response.raise_for_status()
        return EntitySearchResponse.model_validate(response.json())
    
    async def get_paper(
        self,
        pmid: str,
        include_entities: bool = False,
        include_relationships: bool = False,
    ) -> PaperResponse:
        """Get paper by PMID."""
        params = {
            "include_entities": include_entities,
            "include_relationships": include_relationships,
        }
        
        response = await self.client.get(f"/papers/{pmid}", params=params)
        response.raise_for_status()
        return PaperResponse.model_validate(response.json())
    
    async def health(self) -> dict:
        """Check API health."""
        response = await self.client.get("/health")
        response.raise_for_status()
        return response.json()
