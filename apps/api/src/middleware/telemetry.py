"""
Telemetry Middleware

OpenTelemetry integration for distributed tracing and metrics.
"""

from fastapi import FastAPI

from src.config import settings


def setup_telemetry(app: FastAPI) -> None:
    """
    Configure OpenTelemetry for the FastAPI application.
    
    Provides:
    - Distributed tracing across services
    - Request latency metrics
    - Custom spans for Neo4j queries, LLM calls, etc.
    """
    if not settings.enable_telemetry:
        return
    
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        
        # Create resource with service info
        resource = Resource.create({
            "service.name": settings.otel_service_name,
            "service.version": "1.0.0",
        })
        
        # Set up tracer provider
        provider = TracerProvider(resource=resource)
        
        # Configure OTLP exporter
        otlp_exporter = OTLPSpanExporter(
            endpoint=settings.otel_exporter_otlp_endpoint,
            insecure=True,
        )
        
        # Add batch processor for efficient exporting
        provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        
        # Register the tracer provider
        trace.set_tracer_provider(provider)
        
        # Instrument FastAPI
        FastAPIInstrumentor.instrument_app(app)
        
        print("✅ OpenTelemetry configured successfully")
        
    except ImportError:
        print("⚠️ OpenTelemetry dependencies not installed")
    except Exception as e:
        print(f"⚠️ Failed to configure telemetry: {e}")


def get_tracer(name: str = "medgraph"):
    """Get a tracer for custom spans."""
    from opentelemetry import trace
    return trace.get_tracer(name)
