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

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from quiz_builder.database import init_db, get_session
from quiz_builder.models import QuizHistory
from quiz_builder.providers import get_provider_info


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Application lifespan manager.
    
    Handles startup and shutdown events.
    """
    # Startup
    init_db()
    print("✓ Database initialized")
    provider_info = get_provider_info()
    print(f"✓ LLM Provider: {provider_info['provider']} ({provider_info['status']})")
    
    yield
    
    # Shutdown
    print("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="AI Quiz Builder API",
    description="Generate AI-powered quizzes with RAG and dual-provider support",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request ID middleware for observability
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add unique request ID for tracing."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    request.state.start_time = time.time()
    
    response = await call_next(request)
    
    # Add headers for observability
    response.headers["X-Request-ID"] = request_id
    elapsed = time.time() - request.state.start_time
    response.headers["X-Response-Time"] = f"{elapsed:.3f}s"
    
    return response


# Logging middleware for LLM I/O observability
@app.middleware("http")
async def log_llm_operations(request: Request, call_next):
    """
    Log LLM operations for observability.
    
    This middleware captures:
    - Request ID
    - Provider used
    - Operation type (generate/evaluate)
    - Latency
    - Token usage (if available)
    """
    response = await call_next(request)
    
    # Log is populated by route handlers via request.state
    if hasattr(request.state, "llm_log"):
        log = request.state.llm_log
        print(f"[LLM] {log}")
    
    return response


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with consistent format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "request_id": getattr(request.state, "request_id", None),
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
