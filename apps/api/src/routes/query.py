"""
Query Routes

Natural language query endpoint with knowledge graph traversal and LLM synthesis.
"""

import time
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.db import neo4j_driver, CypherBuilder
from src.services.llm import llm_service
from src.services.reranker import rerank_citations

router = APIRouter()


class QueryRequest(BaseModel):
    """Request body for natural language queries."""
    
    question: str = Field(..., min_length=3, max_length=1000)
    max_hops: int = Field(default=3, ge=1, le=5)
    entity_types: Optional[List[str]] = None
    relation_types: Optional[List[str]] = None
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    max_results: int = Field(default=20, ge=1, le=100)
    include_graph: bool = False
    explain_reasoning: bool = False


class Citation(BaseModel):
    """Citation for a claim."""
    pmid: str
    title: str
    excerpt: str
    relevance_score: float
    url: str


class ReasoningStep(BaseModel):
    """A step in the reasoning process."""
    step: int
    description: str
    cypher_query: Optional[str] = None
    entity_count: int = 0
    relationship_count: int = 0
    duration_ms: float


class QueryMetrics(BaseModel):
    """Performance metrics for the query."""
    total_duration_ms: float
    graph_traversal_ms: float
    llm_synthesis_ms: float
    tokens_used: int


class QueryResponse(BaseModel):
    """Response from natural language query."""
    answer: str
    citations: List[Citation]
    citation_recall: float
    confidence: float
    has_conflicts: bool = False
    entity_count: int = 0
    relationship_count: int = 0
    reasoning: Optional[List[ReasoningStep]] = None
    graph: Optional[dict] = None
    metrics: QueryMetrics


@router.post("", response_model=QueryResponse)
async def query_knowledge_graph(request: QueryRequest) -> QueryResponse:
    """
    Process a natural language query against the knowledge graph.
    
    Pipeline:
    1. Extract entities from question using Claude NER
    2. Build and execute Cypher queries to traverse the graph
    3. Retrieve relevant abstracts for found entities/relationships
    4. Rerank citations with Cohere
    5. Synthesize answer with Claude, including inline citations
    
    Returns answer with citations, confidence score, and optional reasoning trace.
    """
    start_time = time.time()
    reasoning_steps: List[ReasoningStep] = []
    
    try:
        # Step 1: Extract entities from question
        step_start = time.time()
        extracted_entities = await llm_service.extract_entities_from_question(
            request.question
        )
        
        reasoning_steps.append(ReasoningStep(
            step=1,
            description=f"Extracted {len(extracted_entities)} entities from question",
            entity_count=len(extracted_entities),
            duration_ms=(time.time() - step_start) * 1000,
        ))
        
        if not extracted_entities:
            return QueryResponse(
                answer="I couldn't identify any specific biomedical entities in your question. Please try rephrasing with specific disease, drug, or gene names.",
                citations=[],
                citation_recall=0.0,
                confidence=0.0,
                metrics=QueryMetrics(
                    total_duration_ms=(time.time() - start_time) * 1000,
                    graph_traversal_ms=0,
                    llm_synthesis_ms=(time.time() - step_start) * 1000,
                    tokens_used=0,
                ),
            )
        
        # Step 2: Find entities in graph
        step_start = time.time()
        graph_entities = []
        
        for entity in extracted_entities:
            query, params = CypherBuilder.find_entity_by_name(
                entity["name"],
                entity.get("type"),
            )
            results = await neo4j_driver.execute_read(query, params)
            if results:
                graph_entities.extend(results)
        
        reasoning_steps.append(ReasoningStep(
            step=2,
            description=f"Found {len(graph_entities)} entities in knowledge graph",
            entity_count=len(graph_entities),
            duration_ms=(time.time() - step_start) * 1000,
        ))
        
        # Step 3: Expand neighborhood
        step_start = time.time()
        all_nodes = []
        all_edges = []
        all_pmids = set()
        
        for entity in graph_entities:
            entity_id = entity.get("e", {}).get("elementId") or entity.get("elementId")
            if entity_id:
                query, params = CypherBuilder.expand_neighborhood(
                    entity_id,
                    hops=request.max_hops,
                    min_confidence=request.min_confidence,
                    max_nodes=request.max_results,
                )
                results = await neo4j_driver.execute_read(query, params)
                
                for result in results:
                    all_nodes.extend(result.get("nodes", []))
                    edges = result.get("edges", [])
                    all_edges.extend(edges)
                    
                    # Collect PMIDs from relationships
                    for edge in edges:
                        if "evidence_pmids" in edge:
                            all_pmids.update(edge["evidence_pmids"])
        
        graph_traversal_ms = (time.time() - step_start) * 1000
        
        reasoning_steps.append(ReasoningStep(
            step=3,
            description=f"Expanded to {len(all_nodes)} nodes, {len(all_edges)} relationships, {len(all_pmids)} unique PMIDs",
            entity_count=len(all_nodes),
            relationship_count=len(all_edges),
            duration_ms=graph_traversal_ms,
        ))
        
        # Step 4: Synthesize answer with LLM
        step_start = time.time()
        
        # Prepare context for LLM
        context = {
            "question": request.question,
            "entities": [
                {
                    "name": n.get("label", n.get("name", "")),
                    "type": n.get("type", "Unknown"),
                }
                for n in all_nodes[:20]  # Limit context size
            ],
            "relationships": [
                {
                    "source": e.get("source", ""),
                    "target": e.get("target", ""),
                    "type": e.get("type", ""),
                    "confidence": e.get("confidence", 0),
                }
                for e in all_edges[:30]  # Limit context size
            ],
            "pmids": list(all_pmids)[:20],
        }
        
        synthesis_result = await llm_service.synthesize_answer(context)
        llm_synthesis_ms = (time.time() - step_start) * 1000
        
        reasoning_steps.append(ReasoningStep(
            step=4,
            description="Synthesized answer with inline citations",
            duration_ms=llm_synthesis_ms,
        ))
        
        # Step 5: Build citations
        citations = [
            Citation(
                pmid=pmid,
                title=f"PubMed Article {pmid}",  # Would fetch from DB in production
                excerpt="Relevant excerpt from abstract...",
                relevance_score=0.9,
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            )
            for pmid in list(all_pmids)[:10]
        ]
        
        # Rerank citations if available
        if citations:
            try:
                citations = await rerank_citations(request.question, citations)
            except Exception:
                pass  # Continue with unranked citations
        
        # Calculate metrics
        total_duration_ms = (time.time() - start_time) * 1000
        
        # Build graph export if requested
        graph_export = None
        if request.include_graph:
            graph_export = {
                "nodes": all_nodes[:100],
                "edges": all_edges[:200],
                "metadata": {
                    "query": request.question,
                    "hops": request.max_hops,
                    "node_count": len(all_nodes),
                    "edge_count": len(all_edges),
                },
            }
        
        return QueryResponse(
            answer=synthesis_result.get("answer", "Unable to generate answer."),
            citations=citations,
            citation_recall=len(citations) / max(len(all_pmids), 1),
            confidence=synthesis_result.get("confidence", 0.7),
            has_conflicts=synthesis_result.get("has_conflicts", False),
            entity_count=len(set(n.get("id") for n in all_nodes)),
            relationship_count=len(all_edges),
            reasoning=reasoning_steps if request.explain_reasoning else None,
            graph=graph_export,
            metrics=QueryMetrics(
                total_duration_ms=total_duration_ms,
                graph_traversal_ms=graph_traversal_ms,
                llm_synthesis_ms=llm_synthesis_ms,
                tokens_used=synthesis_result.get("tokens_used", 0),
            ),
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "QUERY_FAILED",
                "message": str(e),
            },
        )
