"""
Custom exception classes for AI-specific failures.

These exceptions provide clear error semantics and enable
targeted error handling and retry logic.
"""


class QuizBuilderError(Exception):
    """Base exception for all quiz builder errors."""
    pass


class LLMError(QuizBuilderError):
    """Base exception for LLM-related errors."""
    pass


class LLMResponseMalformed(LLMError):
    """
    Raised when LLM returns a response that doesn't match expected schema.
    
    This exception triggers the self-correction retry loop in the generator.
    
    Attributes:
        message: Error description
        raw_response: The malformed response from LLM
        validation_errors: Pydantic validation errors (if available)
    """
    
    def __init__(
        self, 
        message: str, 
        raw_response: str | None = None,
        validation_errors: list[str] | None = None
    ):
        super().__init__(message)
        self.raw_response = raw_response
        self.validation_errors = validation_errors or []
    
    def __str__(self) -> str:
        base = super().__str__()
        if self.validation_errors:
            errors = "\n  - ".join(self.validation_errors)
            return f"{base}\nValidation errors:\n  - {errors}"
        return base


class LLMProviderError(LLMError):
    """
    Raised when LLM provider encounters an error.
    
    This could be due to API failures, rate limiting, authentication issues, etc.
    
    Attributes:
        provider: Name of the provider (Anthropic/Bedrock)
        original_error: The underlying exception from the provider
    """
    
    def __init__(self, message: str, provider: str, original_error: Exception | None = None):
        super().__init__(message)
        self.provider = provider
        self.original_error = original_error
    
    def __str__(self) -> str:
        base = f"[{self.provider}] {super().__str__()}"
        if self.original_error:
            return f"{base}\nOriginal error: {type(self.original_error).__name__}: {self.original_error}"
        return base


class BedrockThrottlingError(LLMProviderError):
    """
    Raised when AWS Bedrock throttles requests.
    
    This exception indicates rate limiting and suggests implementing
    exponential backoff or increasing service quotas.
    """
    
    def __init__(self, message: str = "Bedrock request throttled", original_error: Exception | None = None):
        super().__init__(message, provider="Bedrock", original_error=original_error)


class RetrievalError(QuizBuilderError):
    """
    Raised when external knowledge retrieval fails.
    
    This typically occurs during Wikipedia API failures or network issues
    in the RAG pipeline.
    
    Attributes:
        source: The retrieval source (e.g., "Wikipedia")
        query: The search query that failed
    """
    
    def __init__(self, message: str, source: str = "Unknown", query: str | None = None):
        super().__init__(message)
        self.source = source
        self.query = query
    
    def __str__(self) -> str:
        base = f"[{self.source}] {super().__str__()}"
        if self.query:
            return f"{base} (Query: '{self.query}')"
        return base


class ValidationError(QuizBuilderError):
    """
    Raised when quiz validation fails after maximum retry attempts.
    
    This indicates that the LLM failed to generate a valid quiz
    even after self-correction attempts.
    
    Attributes:
        attempts: Number of attempts made
        last_error: The final validation error
    """
    
    def __init__(self, message: str, attempts: int = 0, last_error: str | None = None):
        super().__init__(message)
        self.attempts = attempts
        self.last_error = last_error
    
    def __str__(self) -> str:
        base = super().__str__()
        if self.attempts > 0:
            base = f"{base} (after {self.attempts} attempts)"
        if self.last_error:
            base = f"{base}\nLast error: {self.last_error}"
        return base


class DatabaseError(QuizBuilderError):
    """
    Raised when database operations fail.
    
    This covers SQLite connection issues, query failures, etc.
    """
    pass


class ConfigurationError(QuizBuilderError):
    """
    Raised when application configuration is invalid or missing.
    
    Examples:
    - Missing API keys
    - Invalid AWS credentials
    - Missing required environment variables
    """
    pass
