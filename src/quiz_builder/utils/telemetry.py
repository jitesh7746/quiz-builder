"""
OpenTelemetry configuration for distributed tracing and metrics.

This module sets up OpenTelemetry instrumentation for:
- HTTP requests (FastAPI auto-instrumentation)
- LLM calls (custom spans with token tracking)
- Database operations (SQLAlchemy auto-instrumentation)
- External API calls (httpx auto-instrumentation)

Configuration via environment variables:
- OTEL_SERVICE_NAME: Service name (default: quiz-builder)
- OTEL_EXPORTER_OTLP_ENDPOINT: OTLP endpoint (default: http://localhost:4317)
- OTEL_TRACES_EXPORTER: Exporter type (otlp, jaeger, console, none)
"""

import os
from typing import Optional

import structlog
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

logger = structlog.get_logger(__name__)


def configure_telemetry(
    service_name: str = "quiz-builder",
    service_version: str = "1.0.0",
    exporter_type: Optional[str] = None,
    otlp_endpoint: Optional[str] = None,
) -> TracerProvider:
    """
    Configure OpenTelemetry tracing with auto-instrumentation.
    
    This sets up distributed tracing for the quiz builder application,
    automatically instrumenting FastAPI, httpx, and SQLAlchemy.
    
    Args:
        service_name: Name of the service (shown in traces)
        service_version: Version for tracking deployments
        exporter_type: Exporter to use (otlp, jaeger, console, none)
        otlp_endpoint: OTLP collector endpoint (for OTLP exporter)
    
    Returns:
        TracerProvider: Configured tracer provider
    
    Environment Variables:
        OTEL_SERVICE_NAME: Override service name
        OTEL_EXPORTER_OTLP_ENDPOINT: OTLP endpoint (default: http://localhost:4317)
        OTEL_TRACES_EXPORTER: Exporter type (default: none in dev)
    
    Example:
        >>> from quiz_builder.utils.telemetry import configure_telemetry
        >>> provider = configure_telemetry(
        ...     service_name="quiz-builder",
        ...     exporter_type="otlp",
        ...     otlp_endpoint="http://jaeger:4317"
        ... )
    """
    # Read from environment if not specified
    service_name = os.getenv("OTEL_SERVICE_NAME", service_name)
    exporter_type = exporter_type or os.getenv("OTEL_TRACES_EXPORTER", "none")
    otlp_endpoint = otlp_endpoint or os.getenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317"
    )
    
    # Create resource with service metadata
    resource = Resource(attributes={
        SERVICE_NAME: service_name,
        SERVICE_VERSION: service_version,
        "deployment.environment": os.getenv("ENVIRONMENT", "development"),
    })
    
    # Create tracer provider
    provider = TracerProvider(resource=resource)
    
    # Configure exporter based on type
    if exporter_type == "otlp":
        try:
            exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
            provider.add_span_processor(BatchSpanProcessor(exporter))
            logger.info("telemetry_configured", exporter="otlp", endpoint=otlp_endpoint)
        except Exception as e:
            logger.error("telemetry_otlp_failed", error=str(e), exc_info=True)
            exporter_type = "console"  # Fallback
    
    if exporter_type == "console":
        # Console exporter for development/debugging
        exporter = ConsoleSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(exporter))
        logger.info("telemetry_configured", exporter="console")
    
    elif exporter_type == "none":
        logger.info("telemetry_disabled", reason="OTEL_TRACES_EXPORTER=none")
    
    # Set global tracer provider
    trace.set_tracer_provider(provider)
    
    # Auto-instrument HTTP clients (for Wikipedia API calls)
    HTTPXClientInstrumentor().instrument()
    
    logger.info(
        "telemetry_initialized",
        service=service_name,
        version=service_version,
        exporter=exporter_type,
    )
    
    return provider


def instrument_fastapi(app):
    """
    Instrument FastAPI application with OpenTelemetry.
    
    This adds automatic span creation for all HTTP requests,
    including metadata like status codes, paths, and errors.
    
    Args:
        app: FastAPI application instance
    
    Example:
        >>> from fastapi import FastAPI
        >>> app = FastAPI()
        >>> instrument_fastapi(app)
    """
    FastAPIInstrumentor.instrument_app(app)
    logger.info("fastapi_instrumented", spans="auto")


def instrument_sqlalchemy(engine):
    """
    Instrument SQLAlchemy engine with OpenTelemetry.
    
    This adds automatic span creation for all database queries,
    including SQL statements and execution times.
    
    Args:
        engine: SQLAlchemy engine instance
    
    Example:
        >>> from sqlmodel import create_engine
        >>> engine = create_engine("sqlite:///quiz.db")
        >>> instrument_sqlalchemy(engine)
    """
    SQLAlchemyInstrumentor().instrument(engine=engine)
    logger.info("sqlalchemy_instrumented", spans="auto")


def get_tracer(name: str = "quiz-builder") -> trace.Tracer:
    """
    Get a tracer for creating custom spans.
    
    Use this to create manual spans for business logic,
    LLM calls, or other operations not auto-instrumented.
    
    Args:
        name: Tracer name (usually module or component name)
    
    Returns:
        Tracer instance for creating spans
    
    Example:
        >>> tracer = get_tracer("quiz-generator")
        >>> with tracer.start_as_current_span("generate_quiz") as span:
        ...     span.set_attribute("topic", "Photosynthesis")
        ...     quiz = generate_quiz("Photosynthesis")
    """
    return trace.get_tracer(name)


def add_span_attributes(**kwargs):
    """
    Add attributes to the current active span.
    
    Useful for adding business context to auto-instrumented spans.
    
    Args:
        **kwargs: Key-value pairs to add as span attributes
    
    Example:
        >>> add_span_attributes(
        ...     user_id="user123",
        ...     quiz_topic="Photosynthesis",
        ...     use_rag=True,
        ... )
    """
    span = trace.get_current_span()
    if span.is_recording():
        for key, value in kwargs.items():
            span.set_attribute(key, value)


def add_span_event(name: str, attributes: Optional[dict] = None):
    """
    Add an event to the current active span.
    
    Events are timestamped annotations within a span,
    useful for marking milestones or errors.
    
    Args:
        name: Event name
        attributes: Optional event attributes
    
    Example:
        >>> add_span_event("llm_call_started", {"model": "gpt-4", "tokens": 100})
    """
    span = trace.get_current_span()
    if span.is_recording():
        span.add_event(name, attributes or {})
