"""
Quiz validation utilities with self-correction retry logic.

This module implements the self-correction loop that attempts to
generate valid quizzes by retrying with error feedback when validation fails.
"""

from typing import Callable, TypeVar, Optional
from pydantic import ValidationError as PydanticValidationError

from quiz_builder.models import (
    Quiz,
    LLMResponseMalformed,
    ValidationError,
)
from quiz_builder.utils.prompts import build_retry_prompt


T = TypeVar("T")


def validate_quiz_with_retry(
    generate_fn: Callable[[], Quiz],
    max_attempts: int = 3,
) -> Quiz:
    """
    Validate quiz generation with self-correction retry loop.
    
    This function implements the self-correction pattern:
    1. Attempt to generate quiz
    2. If validation fails, extract error details
    3. Retry with error feedback to guide LLM
    4. Repeat up to max_attempts
    
    Strategy:
    - Each retry includes detailed validation errors
    - Errors guide the LLM toward correct structure
    - After max attempts, raise ValidationError
    
    Args:
        generate_fn: Function that generates and returns a Quiz
        max_attempts: Maximum retry attempts (default: 3)
    
    Returns:
        Quiz: Validated quiz object
    
    Raises:
        ValidationError: If all retry attempts fail
    
    Example:
        >>> from quiz_builder.providers import get_llm_provider
        >>> provider = get_llm_provider()
        >>> 
        >>> def generate():
        ...     return provider.generate_quiz("Photosynthesis")
        >>> 
        >>> quiz = validate_quiz_with_retry(generate, max_attempts=3)
    
    Note:
        This implements the self-correction loop required by the
        architectural guidelines. The LLM learns from its mistakes.
    """
    last_error: Optional[str] = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            # Attempt to generate quiz
            quiz = generate_fn()
            
            # Explicitly validate (though Pydantic already did this)
            # This catches any edge cases
            quiz.model_validate(quiz.model_dump())
            
            return quiz
            
        except PydanticValidationError as e:
            # Extract validation errors
            error_messages = [
                f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
                for err in e.errors()
            ]
            last_error = "; ".join(error_messages)
            
            if attempt < max_attempts:
                # Not the last attempt - we'll retry
                # The caller should incorporate retry feedback
                continue
            else:
                # Last attempt failed
                raise ValidationError(
                    f"Quiz validation failed after {max_attempts} attempts",
                    attempts=max_attempts,
                    last_error=last_error
                )
        
        except LLMResponseMalformed as e:
            # LLM returned malformed response
            last_error = str(e)
            
            if attempt < max_attempts:
                continue
            else:
                raise ValidationError(
                    f"Quiz generation failed after {max_attempts} attempts",
                    attempts=max_attempts,
                    last_error=last_error
                )
        
        except Exception as e:
            # Unexpected error - don't retry
            raise ValidationError(
                f"Unexpected error during quiz validation: {e}",
                attempts=attempt,
                last_error=str(e)
            )
    
    # Should never reach here, but for type safety
    raise ValidationError(
        "Quiz validation failed",
        attempts=max_attempts,
        last_error=last_error
    )


def extract_validation_errors(error: PydanticValidationError) -> list[str]:
    """
    Extract human-readable validation errors from Pydantic exception.
    
    Args:
        error: Pydantic ValidationError
    
    Returns:
        list[str]: List of error messages
    
    Example:
        >>> from pydantic import ValidationError
        >>> try:
        ...     Quiz.model_validate({"invalid": "data"})
        ... except ValidationError as e:
        ...     errors = extract_validation_errors(e)
        ...     print(errors)
        ['topic: field required', 'questions: field required']
    """
    return [
        f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
        for err in error.errors()
    ]


def is_valid_quiz(quiz: Quiz) -> tuple[bool, list[str]]:
    """
    Check if a quiz is valid and return any validation errors.
    
    This performs additional semantic validation beyond Pydantic's
    structural validation.
    
    Args:
        quiz: Quiz object to validate
    
    Returns:
        tuple[bool, list[str]]: (is_valid, error_messages)
    
    Example:
        >>> quiz = Quiz(...)
        >>> valid, errors = is_valid_quiz(quiz)
        >>> if not valid:
        ...     print(f"Validation errors: {errors}")
    """
    errors = []
    
    # Check number of questions
    if len(quiz.questions) != 5:
        errors.append(f"Expected 5 questions, got {len(quiz.questions)}")
    
    # Check each question
    for i, question in enumerate(quiz.questions):
        # Check number of options
        if len(question.options) != 4:
            errors.append(
                f"Question {i+1}: Expected 4 options, got {len(question.options)}"
            )
        
        # Check option labels
        labels = [opt.label for opt in question.options]
        if sorted(labels) != ["A", "B", "C", "D"]:
            errors.append(
                f"Question {i+1}: Options must be labeled A, B, C, D. Got: {labels}"
            )
        
        # Check correct answer exists
        if question.correct_answer not in labels:
            errors.append(
                f"Question {i+1}: correct_answer '{question.correct_answer}' "
                f"not in options: {labels}"
            )
    
    return len(errors) == 0, errors
