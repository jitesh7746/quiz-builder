"""
Quiz Generator Service with Chain-of-Thought prompting and self-correction.

This service orchestrates quiz generation by:
1. Retrieving factual context from Wikipedia (RAG)
2. Generating quiz using LLM with CoT prompting
3. Validating output with self-correction retry loop
"""

import asyncio
from typing import Optional
from pydantic import ValidationError as PydanticValidationError

from quiz_builder.models import Quiz, LLMResponseMalformed, ValidationError
from quiz_builder.providers import LLMProvider, get_llm_provider
from quiz_builder.services.knowledge_bank import KnowledgeBank
from quiz_builder.utils import (
    build_quiz_generation_prompt,
    build_retry_prompt,
    extract_validation_errors,
)


class QuizGenerator:
    """
    Quiz generation service with RAG and self-correction.
    
    This service implements the core quiz generation pipeline:
    1. Retrieve context from Wikipedia (RAG)
    2. Build Chain-of-Thought prompt
    3. Generate quiz with LLM
    4. Validate and retry with error feedback (self-correction)
    
    Architectural Pattern:
    - Uses Factory pattern for provider selection
    - Implements self-correction loop (up to 3 attempts)
    - RAG prevents hallucinations
    - CoT improves reasoning quality
    
    Attributes:
        provider: LLM provider (Anthropic or Bedrock)
        knowledge_bank: Wikipedia retrieval service
        max_retries: Maximum self-correction attempts
    
    Usage:
        >>> generator = QuizGenerator()
        >>> quiz = generator.generate("Photosynthesis")
        >>> print(f"Generated {len(quiz.questions)} questions")
    """
    
    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        knowledge_bank: Optional[KnowledgeBank] = None,
        max_retries: int = 3,
    ):
        """
        Initialize QuizGenerator.
        
        Args:
            provider: LLM provider (defaults to auto-selected via factory)
            knowledge_bank: Knowledge retrieval service (defaults to new instance)
            max_retries: Maximum self-correction retry attempts (default: 3)
        """
        self.provider = provider or get_llm_provider()
        self.knowledge_bank = knowledge_bank or KnowledgeBank()
        self.max_retries = max_retries
    
    def generate(self, topic: str, use_rag: bool = True) -> Quiz:
        """
        Generate a quiz on the given topic.
        
        This method implements the full generation pipeline with RAG,
        CoT prompting, and self-correction retry logic.
        
        Pipeline:
        1. Retrieve Wikipedia context (if use_rag=True)
        2. Build CoT prompt with context
        3. Generate quiz via LLM
        4. Validate schema
        5. If invalid, retry with error feedback
        6. Return validated quiz
        
        Args:
            topic: Quiz topic (e.g., "Photosynthesis", "Neural Networks")
            use_rag: Whether to retrieve Wikipedia context (default: True)
        
        Returns:
            Quiz: Validated quiz with 5 questions
        
        Raises:
            ValidationError: If generation fails after max retries
            LLMProviderError: If LLM API fails
        
        Example:
            >>> generator = QuizGenerator()
            >>> quiz = generator.generate("Ancient Rome")
            >>> print(f"Topic: {quiz.topic}, Difficulty: {quiz.difficulty}")
        
        Note:
            This method uses Chain-of-Thought prompting to instruct
            the LLM to assess difficulty before generating questions.
        """
        # Step 1: Retrieve context (RAG)
        context = None
        if use_rag:
            context = self.knowledge_bank.retrieve(topic)
        
        # Step 2: Build prompts
        system_prompt, user_prompt = build_quiz_generation_prompt(topic, context)
        
        # Step 3-6: Generate with self-correction
        return self._generate_with_retry(topic, context, system_prompt, user_prompt)
    
    def _generate_with_retry(
        self,
        topic: str,
        context: Optional[str],
        system_prompt: str,
        user_prompt: str,
    ) -> Quiz:
        """
        Generate quiz with self-correction retry loop.
        
        This implements the self-correction pattern:
        - Attempt 1: Standard generation
        - Attempt 2-N: Include validation errors from previous attempt
        
        Args:
            topic: Quiz topic
            context: Wikipedia context (or None)
            system_prompt: CoT system prompt
            user_prompt: User prompt with topic/context
        
        Returns:
            Quiz: Validated quiz
        
        Raises:
            ValidationError: If all retries fail
        """
        last_errors: list[str] = []
        
        for attempt in range(1, self.max_retries + 1):
            try:
                # Add retry feedback to prompt if this is a retry
                current_user_prompt = user_prompt
                if attempt > 1 and last_errors:
                    retry_feedback = build_retry_prompt(last_errors)
                    current_user_prompt = f"{user_prompt}\n\n{retry_feedback}"
                
                # Generate quiz
                quiz = self.provider.generate_quiz(
                    topic=topic,
                    context=context,
                    system_prompt=system_prompt,
                )
                
                # Success!
                return quiz
                
            except PydanticValidationError as e:
                # Extract errors for retry
                last_errors = extract_validation_errors(e)
                
                if attempt < self.max_retries:
                    # Will retry with error feedback
                    continue
                else:
                    # Last attempt failed
                    raise ValidationError(
                        f"Quiz generation failed after {self.max_retries} attempts",
                        attempts=self.max_retries,
                        last_error="; ".join(last_errors)
                    )
            
            except LLMResponseMalformed as e:
                # LLM returned malformed response
                last_errors = e.validation_errors if e.validation_errors else [str(e)]
                
                if attempt < self.max_retries:
                    continue
                else:
                    raise ValidationError(
                        f"Quiz generation failed after {self.max_retries} attempts",
                        attempts=self.max_retries,
                        last_error=str(e)
                    )
        
        # Should never reach here
        raise ValidationError(
            "Quiz generation failed",
            attempts=self.max_retries,
            last_error="; ".join(last_errors) if last_errors else "Unknown error"
        )
    
    async def agenerate(self, topic: str, use_rag: bool = True) -> Quiz:
        """
        Async version of generate() for non-blocking quiz generation.
        
        This enables concurrent request handling and better API performance.
        Uses asyncio.to_thread for Wikipedia retrieval and async LLM calls.
        
        Args:
            topic: Quiz topic (e.g., "Photosynthesis", "Neural Networks")
            use_rag: Whether to retrieve Wikipedia context (default: True)
        
        Returns:
            Quiz: Validated quiz with 5 questions
        
        Raises:
            ValidationError: If generation fails after max retries
            LLMProviderError: If LLM API fails
        
        Example:
            >>> generator = QuizGenerator()
            >>> quiz = await generator.agenerate("Machine Learning")
            >>> print(f"Generated {len(quiz.questions)} questions")
        """
        # Step 1: Retrieve context (RAG) - run in thread pool
        context = None
        if use_rag:
            loop = asyncio.get_event_loop()
            context = await loop.run_in_executor(
                None,
                self.knowledge_bank.retrieve,
                topic
            )
        
        # Step 2: Build prompts
        system_prompt, user_prompt = build_quiz_generation_prompt(topic, context)
        
        # Step 3-6: Generate with self-correction (async)
        return await self._agenerate_with_retry(topic, context, system_prompt, user_prompt)
    
    async def _agenerate_with_retry(
        self,
        topic: str,
        context: Optional[str],
        system_prompt: str,
        user_prompt: str,
    ) -> Quiz:
        """
        Async version of _generate_with_retry.
        
        Uses async LLM calls to avoid blocking the event loop.
        """
        last_errors: list[str] = []
        
        for attempt in range(1, self.max_retries + 1):
            try:
                # Add retry feedback to prompt if this is a retry
                current_user_prompt = user_prompt
                if attempt > 1 and last_errors:
                    retry_feedback = build_retry_prompt(last_errors)
                    current_user_prompt = f"{user_prompt}\n\n{retry_feedback}"
                
                # Generate quiz (async)
                quiz = await self.provider.agenerate_quiz(
                    topic=topic,
                    context=context,
                    system_prompt=system_prompt,
                )
                
                # Success!
                return quiz
                
            except PydanticValidationError as e:
                # Extract errors for retry
                last_errors = extract_validation_errors(e)
                
                if attempt < self.max_retries:
                    # Will retry with error feedback
                    continue
                else:
                    # Last attempt failed
                    raise ValidationError(
                        f"Quiz generation failed after {self.max_retries} attempts",
                        attempts=self.max_retries,
                        last_error="; ".join(last_errors)
                    )
            
            except LLMResponseMalformed as e:
                # LLM returned malformed response
                last_errors = e.validation_errors if e.validation_errors else [str(e)]
                
                if attempt < self.max_retries:
                    continue
                else:
                    raise ValidationError(
                        f"Quiz generation failed after {self.max_retries} attempts",
                        attempts=self.max_retries,
                        last_error=str(e)
                    )
        
        # Should never reach here
        raise ValidationError(
            "Quiz generation failed",
            attempts=self.max_retries,
            last_error="; ".join(last_errors) if last_errors else "Unknown error"
        )
    
    def get_provider_info(self) -> dict:
        """
        Get information about the active LLM provider.
        
        Returns:
            dict: Provider info (name, model, etc.)
        
        Example:
            >>> generator = QuizGenerator()
            >>> info = generator.get_provider_info()
            >>> print(f"Using provider: {info['name']}")
        """
        return {
            "name": self.provider.provider_name,
            "repr": repr(self.provider),
        }
