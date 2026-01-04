"""
Medical Knowledge Graph Q&A API

FastAPI application entry point with middleware, routes, and lifecycle management.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import settings
from src.db.neo4j import neo4j_driver
from src.db.postgres import database
from src.db.redis import redis_client
from src.middleware.rate_limit import RateLimitMiddleware
from src.middleware.telemetry import setup_telemetry
from src.routes import graph, health, ingest, papers, query


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifecycle manager.
    
    Handles startup/shutdown of database connections and other resources.
    """
    # Startup
    print("🚀 Starting Medical Knowledge Graph API...")
    
    # Connect to databases
    await database.connect()
    print("✅ PostgreSQL connected")
    
    await neo4j_driver.verify_connectivity()
    print("✅ Neo4j connected")
    
    await redis_client.ping()
    print("✅ Redis connected")
    
    # Setup telemetry if enabled
    if settings.enable_telemetry:
        setup_telemetry(app)
        print("✅ Telemetry initialized")
    
    print(f"🎯 API ready at http://{settings.api_host}:{settings.api_port}")
    
    yield
    
    # Shutdown
    print("🛑 Shutting down...")
    
    await database.disconnect()
    await neo4j_driver.close()
    await redis_client.close()
    
    print("👋 Goodbye!")


# Create FastAPI application
app = FastAPI(
    title="Medical Knowledge Graph Q&A API",
    description="""
    Biomedical research assistant with knowledge graph traversal and provenance chains.
    
    ## Features
    
    - **Natural Language Queries**: Ask complex biomedical questions
    - **Multi-hop Reasoning**: Traverse relationships across diseases, drugs, and genes
    - **Citation Tracking**: Every fact links back to source papers (PMIDs)
    - **Confidence Scoring**: Aggregate evidence from multiple sources
    - **Graph Visualization**: Export subgraphs for interactive exploration
    
    ## Entity Types
    
    - **Disease**: Medical conditions with ICD-10 codes
    - **Drug**: Pharmaceuticals with approval status
    - **Gene**: Genes with symbols and chromosomal locations
    
    ## Relationship Types
    
    - TREATS: Drug treats Disease
    - ASSOCIATES_WITH: Gene associated with Disease
    - TARGETS: Drug targets Gene
    - INTERACTS_WITH: Drug-drug interaction
    - REGULATES: Gene regulates Gene
    - CAUSES: Entity causes effect
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting middleware
if settings.enable_rate_limiting:
    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=settings.rate_limit_requests_per_minute,
        burst=settings.rate_limit_burst,
    )

# Exception handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler for unhandled errors."""
    import traceback
    import uuid
    
    request_id = str(uuid.uuid4())
    
    # Log the full traceback
    print(f"[{request_id}] Unhandled exception: {exc}")
    traceback.print_exc()
    
    return JSONResponse(
        status_code=500,
        content={
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
            "request_id": request_id,
        },
    )

# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(query.router, prefix="/query", tags=["Query"])
app.include_router(ingest.router, prefix="/ingest", tags=["Ingestion"])
app.include_router(graph.router, prefix="/graph", tags=["Graph"])
app.include_router(papers.router, prefix="/papers", tags=["Papers"])


def run() -> None:
    """Run the API server (for poetry script)."""
    import uvicorn
    
    uvicorn.run(
        "src.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_debug,
    )


if __name__ == "__main__":
    run()
