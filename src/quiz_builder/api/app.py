"""
FastAPI application for quiz builder API.

This module defines the FastAPI application with routes, middleware,
and lifecycle management.
"""

import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from quiz_builder.database import init_db, get_session
from quiz_builder.models import QuizHistory
from quiz_builder.providers import get_provider_info
from quiz_builder.utils.logging_config import configure_logging
from quiz_builder.utils.telemetry import configure_telemetry, instrument_fastapi
from quiz_builder.api.middleware import RequestIDMiddleware


# Configure structured logging
configure_logging(log_level="INFO", json_output=False)
logger = structlog.get_logger(__name__)

# Configure OpenTelemetry tracing
configure_telemetry(service_name="quiz-builder", service_version="1.0.0")


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Application lifespan manager.
    
    Handles startup and shutdown events.
    """
    # Startup
    init_db()
    logger.info("database_initialized")
    
    # Initialize OpenTelemetry instrumentation
    instrument_fastapi(app)
    logger.info("telemetry_instrumented", components=["fastapi", "httpx"])
    
    provider_info = get_provider_info()
    logger.info(
        "llm_provider_ready",
        provider=provider_info['provider'],
        status=provider_info['status'],
        model=provider_info.get('model', 'N/A')
    )
    
    yield
    
    # Shutdown
    logger.info("application_shutdown")


# Create FastAPI app
app = FastAPI(
    title="AI Quiz Builder API",
    description="Generate AI-powered quizzes with RAG and dual-provider support",
    version="0.1.0",
    lifespan=lifespan,
)

# Add request ID middleware (MUST be first for proper context)
app.add_middleware(RequestIDMiddleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with consistent format."""
    logger.warning(
        "http_exception",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "request_id": request.headers.get("X-Request-ID", "unknown"),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.error(
        "unhandled_exception",
        error=str(exc),
        path=request.url.path,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "request_id": request.headers.get("X-Request-ID", "unknown"),
        },
    )


# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    
    Returns API status and active LLM provider information.
    """
    provider_info = get_provider_info()
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "provider": provider_info,
    }


# Import routes
from quiz_builder.api import routes

# Include routes
app.include_router(routes.router)
