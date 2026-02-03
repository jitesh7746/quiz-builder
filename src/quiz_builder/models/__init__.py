"""Models package initialization."""

from quiz_builder.models.quiz import (
    Quiz,
    Question,
    Option,
    UserAnswer,
    QuizSubmission,
    QuizResult,
    QuestionResult,
)
from quiz_builder.models.database import QuizHistory
from quiz_builder.models.exceptions import (
    QuizBuilderError,
    LLMError,
    LLMResponseMalformed,
    LLMProviderError,
    BedrockThrottlingError,
    RetrievalError,
    ValidationError,
    DatabaseError,
    ConfigurationError,
)

__all__ = [
    # Quiz models
    "Quiz",
    "Question",
    "Option",
    "UserAnswer",
    "QuizSubmission",
    "QuizResult",
    "QuestionResult",
    # Database
    "QuizHistory",
    # Exceptions
    "QuizBuilderError",
    "LLMError",
    "LLMResponseMalformed",
    "LLMProviderError",
    "BedrockThrottlingError",
    "RetrievalError",
    "ValidationError",
    "DatabaseError",
    "ConfigurationError",
]
