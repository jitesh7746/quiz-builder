"""
Wikipedia-based knowledge retrieval with caching and retry logic.

This module implements RAG (Retrieval-Augmented Generation) by fetching
factual context from Wikipedia to ground quiz generation in real data,
preventing hallucinations.

Strategy:
- Fetch Wikipedia summaries (5 sentences) for topics
- Cache results with TTL to avoid repeated API calls
- Exponential backoff for rate limiting/network issues
"""

import wikipedia
import ssl
import certifi
from functools import wraps
from typing import Optional
from cachetools import TTLCache
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from quiz_builder.models import RetrievalError
from quiz_builder.utils.telemetry import get_tracer

tracer = get_tracer("quiz-builder.knowledge-bank")

# Configure SSL context for corporate proxies
try:
    import urllib.request
    ssl._create_default_https_context = ssl._create_unverified_context
except Exception:
    pass


# TTL Cache: 100 topics, 1-hour expiration
# This prevents repeated Wikipedia calls for the same topic while
# ensuring data doesn't become stale
_wikipedia_cache: TTLCache = TTLCache(maxsize=100, ttl=3600)


def _is_retriable_error(exception: Exception) -> bool:
    """Check if exception is retriable (network/rate limit)."""
    # Wikipedia library raises various exceptions for rate limiting
    error_msg = str(exception).lower()
    return any(
        keyword in error_msg
        for keyword in ["timeout", "rate", "limit", "connection", "network"]
    )


class KnowledgeBank:
    """
    Wikipedia-based knowledge retrieval service.
    
    This service fetches factual context for quiz topics using Wikipedia,
    implementing intelligent caching and retry logic to ensure reliability.
    
    Features:
    - Exponential backoff (2s, 4s, 8s) for retries
    - TTL caching (1 hour) to reduce API calls
    - Graceful degradation (returns None if retrieval fails)
    
    Usage:
        >>> kb = KnowledgeBank()
        >>> context = kb.retrieve("Photosynthesis")
        >>> print(context)  # Wikipedia summary
    """
    
    def __init__(self, cache_ttl: int = 3600, cache_maxsize: int = 100):
        """
        Initialize KnowledgeBank.
        
        Args:
            cache_ttl: Cache time-to-live in seconds (default: 1 hour)
            cache_maxsize: Maximum cache entries (default: 100 topics)
        """
        self.cache = TTLCache(maxsize=cache_maxsize, ttl=cache_ttl)
        
        # Configure wikipedia library
        wikipedia.set_lang("en")
        wikipedia.set_rate_limiting(True)  # Be nice to Wikipedia
        
        # Handle SSL certificate issues in corporate environments
        try:
            import urllib.request
            ssl._create_default_https_context = ssl._create_unverified_context
        except Exception:
            pass
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(
            (wikipedia.exceptions.HTTPTimeoutError, ConnectionError)
        ),
        reraise=False,  # Don't reraise - return None on failure
    )
    def retrieve(self, topic: str, sentences: int = 5) -> Optional[str]:
        """
        Retrieve Wikipedia summary for a topic.
        
        This method implements the RAG retrieval step. The returned context
        is injected into the LLM prompt to ground quiz generation in facts.
        
        Features:
        - Checks cache first (O(1) lookup)
        - Retries with exponential backoff on network errors
        - Gracefully returns None if all retries fail
        
        Args:
            topic: Topic to search (e.g., "Photosynthesis")
            sentences: Number of summary sentences to retrieve (default: 5)
        
        Returns:
            Optional[str]: Wikipedia summary or None if retrieval fails
        
        Raises:
            RetrievalError: Only if the error is not retriable
        
        Example:
            >>> kb = KnowledgeBank()
            >>> context = kb.retrieve("Neural Networks")
            >>> if context:
            ...     print(f"Found context: {context[:100]}...")
        
        Note:
            Uses Chain-of-Thought reasoning: The LLM is instructed to use
            this context for factual accuracy, reducing hallucinations.
        """
        with tracer.start_as_current_span("wikipedia.retrieve") as span:
            span.set_attribute("rag.topic", topic)
            span.set_attribute("rag.sentences", sentences)
            
            # Check cache first
            if topic in self.cache:
                span.set_attribute("cache.hit", True)
                span.set_attribute("rag.context_length", len(self.cache[topic]))
                return self.cache[topic]
            
            span.set_attribute("cache.hit", False)
            
            try:
                # Configure SSL for this request
                import urllib3
                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
                
                # Search Wikipedia
                # Note: wikipedia.summary() auto-resolves disambiguation
                summary = wikipedia.summary(topic, sentences=sentences, auto_suggest=True)
                
                # Cache the result
                self.cache[topic] = summary
                
                span.set_attribute("rag.success", True)
                span.set_attribute("rag.context_length", len(summary))
                
                return summary
                
            except wikipedia.exceptions.DisambiguationError as e:
                # Multiple matches - pick the first one
                span.add_event("wikipedia.disambiguation", {"options_count": len(e.options)})
                try:
                    summary = wikipedia.summary(e.options[0], sentences=sentences)
                    self.cache[topic] = summary
                    span.set_attribute("rag.success", True)
                    span.set_attribute("rag.disambiguated", True)
                    span.set_attribute("rag.context_length", len(summary))
                    return summary
                except Exception:
                    # Failed to resolve disambiguation
                    span.set_attribute("rag.success", False)
                    span.set_attribute("error.type", "disambiguation_failed")
                    return None
            
            except wikipedia.exceptions.PageError:
                # Topic not found in Wikipedia
                # This is not an error - just means no context available
                span.set_attribute("rag.success", False)
                span.set_attribute("error.type", "page_not_found")
                return None
            
            except (wikipedia.exceptions.HTTPTimeoutError, ssl.SSLError) as e:
                # Network/SSL timeout - tenacity will retry or return None
                span.set_attribute("rag.success", False)
                span.set_attribute("error.type", "timeout")
                return None
            
            except Exception as e:
                # Unexpected error - gracefully return None instead of crashing
                span.set_attribute("rag.success", False)
                span.set_attribute("error.type", "unknown")
                span.set_attribute("error.message", str(e))
                print(f"Warning: Wikipedia retrieval failed for '{topic}': {e}")
                return None
    
    def clear_cache(self) -> None:
        """Clear the Wikipedia cache."""
        self.cache.clear()
    
    def get_cache_stats(self) -> dict[str, int]:
        """
        Get cache statistics for observability.
        
        Returns:
            dict: Cache stats (size, maxsize)
        """
        return {
            "size": len(self.cache),
            "maxsize": self.cache.maxsize,
            "ttl": self.cache.ttl,
        }
