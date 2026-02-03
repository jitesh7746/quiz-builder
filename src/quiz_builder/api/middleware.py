"""
FastAPI middleware for request ID injection and structured logging.

This middleware:
1. Generates/extracts request ID from headers
2. Injects request ID into context variables
3. Logs all HTTP requests with timing
4. Adds request ID to response headers
"""

import time
from typing import Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from quiz_builder.utils.logging_config import set_request_id, clear_request_id


logger = structlog.get_logger(__name__)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add request IDs to all requests.
    
    Request ID Flow:
    1. Check for X-Request-ID header (from client or load balancer)
    2. If not present, generate new UUID
    3. Set in context variables for logging
    4. Add to response headers
    5. Log request/response with timing
    
    Example:
        app = FastAPI()
        app.add_middleware(RequestIDMiddleware)
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and inject request ID.
        
        Args:
            request: Incoming HTTP request
            call_next: Next middleware/route handler
            
        Returns:
            Response with request ID header
        """
        # Extract or generate request ID
        request_id = request.headers.get("X-Request-ID") or request.headers.get("X-Correlation-ID")
        request_id = set_request_id(request_id)
        
        # Log request start
        start_time = time.time()
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            query=str(request.query_params),
            client_host=request.client.host if request.client else None,
        )
        
        try:
            # Process request
            response = await call_next(request)
            
            # Calculate duration
            duration_ms = (time.time() - start_time) * 1000
            
            # Log response
            logger.info(
                "request_completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=round(duration_ms, 2),
            )
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            
            return response
            
        except Exception as exc:
            # Log error
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                "request_failed",
                method=request.method,
                path=request.url.path,
                duration_ms=round(duration_ms, 2),
                error=str(exc),
                exc_info=True,
            )
            raise
            
        finally:
            # Clear request ID from context
            clear_request_id()
