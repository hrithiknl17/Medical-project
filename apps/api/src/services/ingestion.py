"""
Ingestion Service

Background job processing for PubMed paper ingestion.
"""

import asyncio
from typing import List, Optional

from src.config import settings
from src.db import neo4j_driver, redis_client, CypherBuilder
from src.services.pubmed import pubmed_client
from src.services.llm import llm_service


async def start_ingestion_job(
    job_id: str,
    pmids: List[str],
    force: bool = False,
    callback_url: Optional[str] = None,
) -> None:
    """
    Process a batch of PMIDs for ingestion.
    
    Pipeline:
    1. Fetch abstracts from PubMed (batch 200)
    2. Check for existing papers (idempotency via hash)
    3. Extract entities via Claude NER
    4. Extract relationships via Claude
    5. Batch write to Neo4j (transactions of 1000 nodes)
    
    Features:
    - Idempotent: uses abstract hash to skip duplicates
    - Partial failure handling: continues if one paper fails
    - Progress updates via Redis
    - DLQ for parse failures
    """
    await redis_client.set(f"job:{job_id}:status", "fetching")
    
    try:
        # Fetch abstracts in batches
        papers = await pubmed_client.fetch_abstracts(pmids)
        
        await redis_client.set(f"job:{job_id}:status", "extracting")
        
        # Process papers with concurrency limit
        semaphore = asyncio.Semaphore(settings.worker_concurrency)
        
        async def process_paper(paper: dict) -> Optional[dict]:
            async with semaphore:
                return await _process_single_paper(paper, job_id, force)
        
        # Process all papers
        tasks = [process_paper(paper) for paper in papers]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Collect successful extractions
        extractions = []
        for result in results:
            if isinstance(result, Exception):
                # Track failures
                failed = int(await redis_client.get(f"job:{job_id}:failed") or 0)
                await redis_client.set(f"job:{job_id}:failed", str(failed + 1))
            elif result:
                extractions.append(result)
        
        # Batch write to Neo4j
        await redis_client.set(f"job:{job_id}:status", "writing")
        await _batch_write_to_neo4j(extractions, job_id)
        
        # Mark as completed
        await redis_client.set(f"job:{job_id}:status", "completed")
        
        # Callback if configured
        if callback_url:
            await _send_callback(callback_url, job_id, "completed")
            
    except Exception as e:
        print(f"Ingestion job {job_id} failed: {e}")
        await redis_client.set(f"job:{job_id}:status", "failed")
        
        if callback_url:
            await _send_callback(callback_url, job_id, "failed")


async def _process_single_paper(
    paper: dict,
    job_id: str,
    force: bool,
) -> Optional[dict]:
    """Process a single paper through the extraction pipeline."""
    pmid = paper.get("pmid")
    abstract = paper.get("abstract", "")
    abstract_hash = paper.get("abstract_hash", "")
    
    if not abstract:
        return None
    
    # Check for existing (idempotency)
    if not force:
        existing = await _check_paper_exists(abstract_hash)
        if existing:
            # Track as skipped
            await redis_client.incr(f"job:{job_id}:completed")
            return None
    
    try:
        # Extract entities and relationships
        extraction = await llm_service.extract_entities_from_abstract(
            abstract,
            pmid,
        )
        
        # Track progress
        await redis_client.incr(f"job:{job_id}:completed")
        
        return {
            "pmid": pmid,
            "paper": paper,
            "entities": extraction.get("entities", []),
            "relationships": extraction.get("relationships", []),
        }
        
    except Exception as e:
        print(f"Failed to process paper {pmid}: {e}")
        # Add to DLQ
        await redis_client.set(
            f"dlq:{job_id}:{pmid}",
            str(e),
            ex=86400,  # 24 hour TTL
        )
        return None


async def _check_paper_exists(abstract_hash: str) -> bool:
    """Check if paper with this abstract hash already exists."""
    query = """
        MATCH (p:Paper {abstract_hash: $hash})
        RETURN count(p) > 0 as exists
    """
    results = await neo4j_driver.execute_read(
        query,
        {"hash": abstract_hash},
    )
    return results[0].get("exists", False) if results else False


async def _batch_write_to_neo4j(
    extractions: List[dict],
    job_id: str,
) -> None:
    """
    Write all extractions to Neo4j in batches.
    
    Commits every 1000 nodes to prevent memory issues
    and allow partial progress on large ingestions.
    """
    queries = []
    
    for extraction in extractions:
        pmid = extraction["pmid"]
        paper = extraction["paper"]
        
        # Create Paper node
        paper_query = """
            MERGE (p:Paper {pmid: $pmid})
            ON CREATE SET
                p.title = $title,
                p.abstract = $abstract,
                p.abstract_hash = $abstract_hash,
                p.journal = $journal,
                p.publication_date = $pub_date,
                p.authors = $authors,
                p.mesh_terms = $mesh_terms,
                p.processed = true,
                p.ingested_at = datetime()
            RETURN p
        """
        queries.append((paper_query, {
            "pmid": pmid,
            "title": paper.get("title", ""),
            "abstract": paper.get("abstract", ""),
            "abstract_hash": paper.get("abstract_hash", ""),
            "journal": paper.get("journal", ""),
            "pub_date": paper.get("publication_date", ""),
            "authors": paper.get("authors", []),
            "mesh_terms": paper.get("mesh_terms", []),
        }))
        
        # Create entity nodes
        for entity in extraction.get("entities", []):
            entity_type = entity.get("type", "Entity")
            if entity_type not in ["Disease", "Drug", "Gene"]:
                continue
                
            entity_query, params = CypherBuilder.create_or_merge_entity(
                entity_type,
                entity.get("name", ""),
                {
                    "confidence": entity.get("confidence", 0.9),
                    "synonyms": [],
                },
            )
            queries.append((entity_query, params))
        
        # Create relationships
        for rel in extraction.get("relationships", []):
            rel_type = rel.get("relation", "RELATED_TO")
            if rel_type not in ["TREATS", "ASSOCIATES_WITH", "TARGETS", "INTERACTS_WITH", "REGULATES", "CAUSES"]:
                continue
                
            rel_query, params = CypherBuilder.create_relationship(
                rel.get("source", ""),
                rel.get("source_type", "Entity"),
                rel.get("target", ""),
                rel.get("target_type", "Entity"),
                rel_type,
                {
                    "confidence": rel.get("confidence", 0.9),
                    "pmid": pmid,
                },
            )
            queries.append((rel_query, params))
    
    # Batch write
    if queries:
        batch_size = settings.neo4j_batch_size
        total_written = await neo4j_driver.batch_write(queries, batch_size)
        print(f"Job {job_id}: Wrote {total_written} operations to Neo4j")


async def _send_callback(url: str, job_id: str, status: str) -> None:
    """Send webhook callback on job completion."""
    import httpx
    
    try:
        async with httpx.AsyncClient() as client:
            await client.post(
                url,
                json={"job_id": job_id, "status": status},
                timeout=10.0,
            )
    except Exception as e:
        print(f"Callback failed: {e}")
