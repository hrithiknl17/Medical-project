"""
Papers Routes

Endpoints for fetching paper metadata and content.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()


class Paper(BaseModel):
    """Paper metadata."""
    pmid: str
    title: str
    abstract: str
    authors: List[str]
    journal: str
    publication_date: str
    doi: Optional[str] = None
    mesh_terms: List[str] = []
    processed: bool = False


class PaperResponse(BaseModel):
    """Response with paper details."""
    paper: Paper
    entities: Optional[List[dict]] = None
    relationships: Optional[List[dict]] = None


@router.get("/{pmid}", response_model=PaperResponse)
async def get_paper(
    pmid: str,
    include_entities: bool = Query(default=False),
    include_relationships: bool = Query(default=False),
) -> PaperResponse:
    """
    Get paper metadata and optional extracted data.
    
    Returns paper details from PubMed and optionally
    the entities and relationships extracted from it.
    """
    # In production, would fetch from database or PubMed API
    # For now, return placeholder
    
    return PaperResponse(
        paper=Paper(
            pmid=pmid,
            title=f"Paper {pmid}",
            abstract="Abstract text would be here...",
            authors=["Author A", "Author B"],
            journal="Journal Name",
            publication_date="2024-01-01",
            doi=f"10.1234/example.{pmid}",
            mesh_terms=["Term1", "Term2"],
            processed=True,
        ),
        entities=[
            {"name": "Example Disease", "type": "Disease"},
            {"name": "Example Drug", "type": "Drug"},
        ] if include_entities else None,
        relationships=[
            {
                "source": "Example Drug",
                "target": "Example Disease",
                "type": "TREATS",
                "confidence": 0.9,
            },
        ] if include_relationships else None,
    )
