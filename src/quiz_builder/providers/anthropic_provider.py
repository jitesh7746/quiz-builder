"""
Anthropic provider implementation using direct API.

Uses Claude 3.5 Sonnet with tool calling for structured output.
Leverages the `instructor` library to auto-bind Pydantic models.
"""

import os
import asyncio
from typing import Any
import instructor
from anthropic import Anthropic
from pydantic import ValidationError as PydanticValidationError

from quiz_builder.providers.base import LLMProvider
from quiz_builder.models import Quiz, LLMResponseMalformed, LLMProviderError


class AnthropicProvider(LLMProvider):
    """
    Anthropic direct API provider using Claude 3.5 Sonnet.
    
    This provider uses the `instructor` library to wrap the Anthropic client,
    which automatically handles tool calling to enforce Pydantic schemas.
    
    Strategy:
    - Model: claude-3-5-sonnet-20241022
    - Tool use: Enforced via instructor's response_model parameter
    - Max tokens: 4096 (sufficient for 5 questions)
    
    Attributes:
        client: Instructor-wrapped Anthropic client
        model: Claude model identifier
    """
    
    MODEL = "claude-3-5-sonnet-20241022"
    MAX_TOKENS = 4096
    
    def __init__(self, api_key: str | None = None):
        """
        Initialize Anthropic provider.
        
        Args:
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
        
        Raises:
            LLMProviderError: If API key is missing or invalid
        """
        api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not api_key or api_key == "your_anthropic_key_here":
            raise LLMProviderError(
                "ANTHROPIC_API_KEY not configured",
                provider="Anthropic"
            )
        
        try:
            # Wrap Anthropic client with instructor for structured output
            self.client = instructor.from_anthropic(Anthropic(api_key=api_key))
            # Allow overriding the Anthropic model via env var for compatibility
            self.model = os.getenv("ANTHROPIC_MODEL", self.MODEL)
        except Exception as e:
            raise LLMProviderError(
                f"Failed to initialize Anthropic client: {e}",
                provider="Anthropic",
                original_error=e
            )
    
    @property
    def provider_name(self) -> str:
        return "Anthropic"
    
    def generate_quiz(
        self,
        topic: str,
        context: str | None = None,
        system_prompt: str | None = None,
    ) -> Quiz:
        """
        Generate a structured quiz using Claude 3.5 Sonnet.
        
        Uses instructor to automatically enforce the Quiz schema via tool calling.
        The LLM must return a response that validates against the Quiz model.
        
        Args:
            topic: Quiz topic
            context: RAG context (Wikipedia summary)
            system_prompt: System prompt (with CoT instructions)
        
        Returns:
            Quiz: Validated quiz object
        
        Raises:
            LLMResponseMalformed: If Quiz validation fails
            LLMProviderError: If API call fails
        """
        try:
            # Build user prompt
            user_message = f"Generate a quiz on the topic: {topic}"
            if context:
                user_message += f"\n\nContext (factual information):\n{context}"
            
            # Use instructor to enforce Quiz schema
            quiz: Quiz = self.client.messages.create(
                model=self.model,
                max_tokens=self.MAX_TOKENS,
                system=system_prompt or self._default_system_prompt(),
                messages=[{"role": "user", "content": user_message}],
                response_model=Quiz,  # instructor handles tool calling automatically
            )
            
            return quiz
            
        except PydanticValidationError as e:
            # Quiz schema validation failed
            error_messages = [f"{err['loc']}: {err['msg']}" for err in e.errors()]
            raise LLMResponseMalformed(
                "Anthropic returned invalid quiz structure",
                validation_errors=error_messages
            )
        except Exception as e:
            # API or network error
            raise LLMProviderError(
                f"Anthropic API call failed: {e}",
                provider="Anthropic",
                original_error=e
            )
    
    def generate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: str | None = None,
    ) -> str:
        """
        Generate explanation for answer correctness.
        
        Uses simple text generation (no structured output needed).
        
        Args:
            question: Question text
            correct_answer: Correct option text
            user_answer: User's selected option text
            context: Optional topic context
        
        Returns:
            str: Explanation (2-3 sentences)
        """
        try:
            is_correct = correct_answer == user_answer
            prompt = (
                f"Question: {question}\n"
                f"Correct answer: {correct_answer}\n"
                f"User selected: {user_answer}\n\n"
            )
            
            if is_correct:
                prompt += "Explain why this answer is correct (2-3 sentences)."
            else:
                prompt += (
                    "Explain why the user's answer is incorrect and "
                    "why the correct answer is right (2-3 sentences)."
                )
            
            if context:
                prompt += f"\n\nContext: {context}"
            
            # Use standard Anthropic client for text generation
            client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            response = client.messages.create(
                model=self.model,
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}]
            )
            
            # Extract text from response
            return response.content[0].text
            
        except Exception as e:
            raise LLMProviderError(
                f"Failed to generate explanation: {e}",
                provider="Anthropic",
                original_error=e
            )
    
    async def agenerate_quiz(
        self,
        topic: str,
        context: str | None = None,
        system_prompt: str | None = None,
    ) -> Quiz:
        """
        Async version of generate_quiz.
        
        Runs synchronous Anthropic API call in thread pool to avoid blocking.
        
        Args:
            topic: Quiz topic
            context: RAG context (Wikipedia summary)
            system_prompt: System prompt (with CoT instructions)
        
        Returns:
            Quiz: Validated quiz object
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.generate_quiz,
            topic,
            context,
            system_prompt
        )
    
    async def agenerate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: str | None = None,
    ) -> str:
        """
        Async version of generate_explanation.
        
        Runs synchronous Anthropic API call in thread pool.
        
        Args:
            question: Question text
            correct_answer: Correct option text
            user_answer: User's selected option text
            context: Optional topic context
        
        Returns:
            str: Explanation (2-3 sentences)
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.generate_explanation,
            question,
            correct_answer,
            user_answer,
            context
        )
    
    def _default_system_prompt(self) -> str:
        """Default Chain-of-Thought system prompt."""
        return (
            "You are an expert quiz generator. Generate educational quizzes "
            "with accurate, well-researched questions.\n\n"
            "Instructions:\n"
            "1. First, think about the topic's difficulty level (Easy/Medium/Hard)\n"
            "2. Generate exactly 5 multiple-choice questions\n"
            "3. Each question must have exactly 4 options (A, B, C, D)\n"
            "4. Ensure only one option is correct\n"
            "5. Make questions challenging but fair\n"
            "6. Use the provided context (if any) to ensure factual accuracy\n\n"
            "Generate quizzes that are educational, accurate, and engaging."
        )
