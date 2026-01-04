"""
Reranker Service

Cohere reranking for citation relevance.
"""

from typing import List

import cohere

from src.config import settings


class RerankerService:
    """
    Cohere reranker for citation relevance scoring.
    """
    
    def __init__(self) -> None:
        self._client: cohere.Client | None = None
    
    @property
    def client(self) -> cohere.Client:
        if self._client is None:
            self._client = cohere.Client(api_key=settings.cohere_api_key)
        return self._client
    
    async def rerank(
        self,
        query: str,
        documents: List[dict],
        top_k: int = 10,
    ) -> List[dict]:
        """
        Rerank documents by relevance to query.
        
        Uses Cohere's rerank endpoint.
        """
        if not documents or not settings.cohere_api_key:
            return documents[:top_k]
        
        # Prepare documents for reranking
        doc_texts = [
            f"{d.get('title', '')} {d.get('excerpt', '')}"
            for d in documents
        ]
        
        try:
            response = self.client.rerank(
                model="rerank-english-v2.0",
                query=query,
                documents=doc_texts,
                top_n=min(top_k, len(documents)),
            )
            
            # Reorder documents based on rerank results
            reranked = []
            for result in response.results:
                doc = documents[result.index].copy()
                doc["relevance_score"] = result.relevance_score
                reranked.append(doc)
            
            return reranked
            
        except Exception as e:
            print(f"Reranking failed: {e}")
            return documents[:top_k]


# Global reranker instance
reranker_service = RerankerService()


async def rerank_citations(
    query: str,
    citations: List[dict],
    top_k: int = 10,
) -> List[dict]:
    """Convenience function for reranking citations."""
    return await reranker_service.rerank(query, citations, top_k)
