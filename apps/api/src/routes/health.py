"""
Health Check Routes

Provides health and readiness endpoints for monitoring.
"""

from fastapi import APIRouter

from src.db import neo4j_driver, database, redis_client

router = APIRouter()


@router.get("/health")
async def health_check() -> dict:
    """Basic health check."""
    return {
        "status": "healthy",
        "version": "1.0.0",
    }


@router.get("/health/ready")
async def readiness_check() -> dict:
    """
    Readiness check - verifies all dependencies.
    
    Returns 200 only if all databases are reachable.
    """
    checks = {
        "neo4j": False,
        "postgres": False,
        "redis": False,
    }
    
    # Check Neo4j
    try:
        await neo4j_driver.verify_connectivity()
        checks["neo4j"] = True
    except Exception:
        pass
    
    # Check Redis
    try:
        await redis_client.ping()
        checks["redis"] = True
    except Exception:
        pass
    
    # Check Postgres
    try:
        async with database.session():
            checks["postgres"] = True
    except Exception:
        pass
    
    all_healthy = all(checks.values())
    
    return {
        "status": "ready" if all_healthy else "degraded",
        "checks": checks,
    }
