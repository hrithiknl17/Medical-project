"""
Ingestion Routes

Endpoints for triggering PubMed ingestion and checking job status.
"""

import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from src.db import redis_client
from src.services.pubmed import pubmed_client
from src.services.ingestion import start_ingestion_job

router = APIRouter()


class IngestRequest(BaseModel):
    """Request to trigger PubMed ingestion."""
    
    pmids: Optional[List[str]] = Field(None, description="List of PubMed IDs")
    query: Optional[str] = Field(None, description="Search query for PubMed")
    max_papers: int = Field(default=100, ge=1, le=10000)
    force: bool = Field(default=False, description="Re-process existing papers")
    callback_url: Optional[str] = None


class IngestResponse(BaseModel):
    """Response from ingestion request."""
    
    job_id: str
    status: str
    paper_count: int
    estimated_seconds: Optional[int] = None
    message: str


class JobProgress(BaseModel):
    """Progress metrics for a job."""
    total: int
    completed: int
    failed: int
    percentage: float


class JobStatus(BaseModel):
    """Detailed job status."""
    
    job_id: str
    status: str
    progress: JobProgress
    message: str


@router.post("", response_model=IngestResponse)
async def trigger_ingestion(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
) -> IngestResponse:
    """
    Trigger PubMed paper ingestion.
    
    Can ingest by:
    - List of specific PMIDs
    - PubMed search query
    
    Returns a job ID for tracking progress.
    """
    if not request.pmids and not request.query:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_REQUEST",
                "message": "Either pmids or query must be provided",
            },
        )
    
    # Generate job ID
    job_id = str(uuid.uuid4())
    
    # If query provided, search PubMed for PMIDs
    pmids = request.pmids or []
    
    if request.query:
        try:
            search_results = await pubmed_client.search(
                request.query,
                max_results=request.max_papers,
            )
            pmids = search_results.get("pmids", [])
        except Exception as e:
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "PUBMED_ERROR",
                    "message": f"Failed to search PubMed: {str(e)}",
                },
            )
    
    if not pmids:
        return IngestResponse(
            job_id=job_id,
            status="completed",
            paper_count=0,
            message="No papers found matching the criteria",
        )
    
    # Initialize job status in Redis
    await redis_client.set(
        f"job:{job_id}:status",
        "pending",
        ex=86400,  # 24 hour TTL
    )
    await redis_client.set(f"job:{job_id}:total", str(len(pmids)))
    await redis_client.set(f"job:{job_id}:completed", "0")
    await redis_client.set(f"job:{job_id}:failed", "0")
    
    # Start background ingestion
    background_tasks.add_task(
        start_ingestion_job,
        job_id,
        pmids,
        request.force,
        request.callback_url,
    )
    
    # Estimate time (roughly 2 seconds per paper)
    estimated_seconds = len(pmids) * 2
    
    return IngestResponse(
        job_id=job_id,
        status="pending",
        paper_count=len(pmids),
        estimated_seconds=estimated_seconds,
        message=f"Queued {len(pmids)} papers for ingestion",
    )


@router.get("/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: str) -> JobStatus:
    """
    Get the status of an ingestion job.
    
    Poll this endpoint to track progress.
    """
    status = await redis_client.get(f"job:{job_id}:status")
    
    if status is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "JOB_NOT_FOUND",
                "message": f"Job {job_id} not found",
            },
        )
    
    total = int(await redis_client.get(f"job:{job_id}:total") or 0)
    completed = int(await redis_client.get(f"job:{job_id}:completed") or 0)
    failed = int(await redis_client.get(f"job:{job_id}:failed") or 0)
    
    percentage = (completed + failed) / max(total, 1) * 100
    
    return JobStatus(
        job_id=job_id,
        status=status,
        progress=JobProgress(
            total=total,
            completed=completed,
            failed=failed,
            percentage=round(percentage, 1),
        ),
        message=f"Processed {completed + failed}/{total} papers",
    )
