"""
Application Configuration

Uses pydantic-settings for type-safe environment variable management.
"""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # ==========================================================================
    # API Server
    # ==========================================================================
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_debug: bool = False
    
    # ==========================================================================
    # Neo4j
    # ==========================================================================
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "medgraph_dev_2024"
    neo4j_max_connection_pool_size: int = 50
    neo4j_connection_acquisition_timeout: int = 60
    neo4j_batch_size: int = 1000
    
    # ==========================================================================
    # PostgreSQL
    # ==========================================================================
    database_url: str = "postgresql+asyncpg://medgraph:medgraph_dev_2024@localhost:5432/medgraph"
    
    # ==========================================================================
    # Redis
    # ==========================================================================
    redis_url: str = "redis://localhost:6379/0"
    
    # ==========================================================================
    # AI Services
    # ==========================================================================
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    gemini_max_tokens: int = 4096
    
    cohere_api_key: str = ""
    
    # ==========================================================================
    # PubMed
    # ==========================================================================
    pubmed_api_key: str = ""
    pubmed_email: str = ""
    pubmed_requests_per_second: int = 10
    
    # ==========================================================================
    # Rate Limiting
    # ==========================================================================
    enable_rate_limiting: bool = True
    rate_limit_requests_per_minute: int = 60
    rate_limit_burst: int = 10
    
    # ==========================================================================
    # Security
    # ==========================================================================
    jwt_secret: str = "your-super-secret-jwt-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24
    
    @property
    def cors_origins(self) -> List[str]:
        """Parse CORS origins from environment."""
        origins = "http://localhost:3000,http://localhost:8000"
        return [o.strip() for o in origins.split(",")]
    
    # ==========================================================================
    # Telemetry
    # ==========================================================================
    enable_telemetry: bool = False
    otel_service_name: str = "medgraph-api"
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    
    # ==========================================================================
    # Worker Settings
    # ==========================================================================
    worker_concurrency: int = 5
    worker_max_retries: int = 3
    worker_retry_delay_ms: int = 1000
    
    # ==========================================================================
    # Feature Flags
    # ==========================================================================
    enable_graphql_subscriptions: bool = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
