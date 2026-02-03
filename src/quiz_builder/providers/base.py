"""
Abstract base class for LLM providers.

This interface defines the contract that all LLM providers must implement,
enabling the Factory pattern for provider selection and fallback logic.
"""

from abc import ABC, abstractmethod
from typing import Any
from quiz_builder.models import Quiz
from quiz_builder.utils.telemetry import get_tracer, add_span_attributes


tracer = get_tracer("quiz-builder.providers")


class LLMProvider(ABC):
    """
    Abstract LLM provider interface.
    
    All provider implementations (Anthropic, Bedrock) must inherit from this
    class and implement the generate_quiz method with structured output support.
    
    This abstraction enables:
    - Transparent provider switching
    - Fallback logic (Anthropic → Bedrock)
    - Unified error handling
    - Easy testing with mock providers
    """
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the provider name for logging/observability."""
        pass
    
    @abstractmethod
    def generate_quiz(
        self,
        topic: str,
        context: str | None = None,
        system_prompt: str | None = None,
    ) -> Quiz:
        """
        Generate a structured quiz using the LLM (synchronous).
        
        This method enforces structured output by using the Quiz Pydantic schema.
        Implementations should use tool calling/function calling to guarantee
        the response matches the Quiz schema.
        
        Args:
            topic: The quiz topic (e.g., "Photosynthesis")
            context: Optional retrieved context from RAG (Wikipedia summary)
            system_prompt: Optional system prompt override (defaults to CoT prompt)
        
        Returns:
            Quiz: A validated Quiz object with 5 questions
        
        Raises:
            LLMResponseMalformed: If response doesn't match Quiz schema
            LLMProviderError: If provider API fails
        
        Note:
            This method uses Chain-of-Thought prompting to assess difficulty
            before generating questions. See utils/prompts.py for details.
        """
        pass
    
    @abstractmethod
    async def agenerate_quiz(
        self,
        topic: str,
        context: str | None = None,
        system_prompt: str | None = None,
    ) -> Quiz:
        """
        Generate a structured quiz using the LLM (asynchronous).
        
        Async version of generate_quiz() for non-blocking LLM calls.
        Enables concurrent request handling and better API performance.
        
        Args:
            topic: The quiz topic (e.g., "Photosynthesis")
            context: Optional retrieved context from RAG (Wikipedia summary)
            system_prompt: Optional system prompt override (defaults to CoT prompt)
        
        Returns:
            Quiz: A validated Quiz object with 5 questions
        
        Raises:
            LLMResponseMalformed: If response doesn't match Quiz schema
            LLMProviderError: If provider API fails
        """
        pass
    
    @abstractmethod
    def generate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: str | None = None,
    ) -> str:
        """Generate explanation (synchronous)."""
        pass
    
    @abstractmethod
    async def agenerate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: str | None = None,
    ) -> str:
        """
        Generate an explanation for why an answer is correct/incorrect.
        
        This method is used by the Evaluator Service to provide feedback
        after quiz submission.
        
        Args:
            question: The quiz question text
            correct_answer: The correct answer text
            user_answer: The user's selected answer text
            context: Optional context about the topic
        
        Returns:
            str: A clear explanation (2-3 sentences)
        
        Raises:
            LLMProviderError: If provider API fails
        """
        pass
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self.provider_name}>"
