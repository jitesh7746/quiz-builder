"""
Structured logging configuration for production observability.

This module configures structlog for JSON-formatted logging with:
- Request IDs for distributed tracing
- Consistent timestamp formatting
- Stack trace capturing on errors
- Context preservation across async boundaries
"""

import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Any, Dict

import structlog
from structlog.typing import EventDict


# Context variable for request ID (thread-safe and async-safe)
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def get_request_id() -> str:
    """Get current request ID from context."""
    return request_id_ctx.get() or ""


def set_request_id(request_id: str | None = None) -> str:
    """
    Set request ID in context.
    
    Args:
        request_id: Optional request ID (generates UUID if None)
        
    Returns:
        The request ID that was set
    """
    rid = request_id or str(uuid.uuid4())
    request_id_ctx.set(rid)
    return rid


def clear_request_id() -> None:
    """Clear request ID from context."""
    request_id_ctx.set("")


def add_request_id(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """
    Processor to add request_id to all log entries.
    
    This runs for every log statement and injects the current request ID
    from context variables.
    """
    request_id = get_request_id()
    if request_id:
        event_dict["request_id"] = request_id
    return event_dict


def add_app_context(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add application-level context to logs."""
    event_dict["app"] = "quiz-builder"
    event_dict["env"] = "production"  # Could be read from env var
    return event_dict


def configure_logging(
    log_level: str = "INFO",
    json_output: bool = True,
) -> None:
    """
    Configure structured logging for the application.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        json_output: If True, output JSON logs (production). If False, use console format (dev)
        
    Example:
        >>> configure_logging(log_level="DEBUG", json_output=False)
        >>> logger = structlog.get_logger()
        >>> logger.info("quiz_generated", topic="Photosynthesis", question_count=5)
    """
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper()),
    )
    
    # Silence noisy loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("botocore").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    
    # Configure structlog processors
    shared_processors = [
        structlog.contextvars.merge_contextvars,  # Merge context vars
        add_request_id,  # Add request ID
        add_app_context,  # Add app metadata
        structlog.stdlib.add_log_level,  # Add log level
        structlog.stdlib.add_logger_name,  # Add logger name
        structlog.stdlib.PositionalArgumentsFormatter(),  # Handle positional args
        structlog.processors.TimeStamper(fmt="iso", utc=True),  # ISO timestamps
        structlog.processors.StackInfoRenderer(),  # Render stack traces
        structlog.processors.format_exc_info,  # Format exceptions
    ]
    
    if json_output:
        # Production: JSON output
        processors = shared_processors + [
            structlog.processors.JSONRenderer()
        ]
    else:
        # Development: Console output with colors
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True)
        ]
    
    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


# Default configuration (can be overridden by calling configure_logging())
configure_logging(log_level="INFO", json_output=False)
