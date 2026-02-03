"""
LangGraph state definition for quiz generation workflow.

This module defines the state schema for the LangGraph-based quiz
generation pipeline with self-correction and retry logic.
"""

from typing import TypedDict, Optional
from quiz_builder.models import Quiz


class QuizState(TypedDict, total=False):
    """
    State schema for LangGraph quiz generation workflow.
    
    This TypedDict tracks the complete lifecycle of quiz generation:
    1. Research phase: topic → context
    2. Generation phase: topic + context → quiz
    3. Validation phase: quiz → errors (if any)
    4. Retry logic: errors → regeneration (up to 3 iterations)
    
    Attributes:
        topic: User-provided quiz topic (e.g., "Photosynthesis")
        context: Grounding facts from Wikipedia (RAG)
        quiz: Generated Quiz object (None until successfully generated)
        errors: List of validation error messages for retry feedback
        iterations: Counter to prevent infinite retry loops (max 3)
        node_log: Execution trace for observability (e.g., ["research", "generator"])
    """
    
    # Required field
    topic: str
    
    # Optional fields (populated during workflow)
    context: Optional[str]
    quiz: Optional[Quiz]
    errors: list[str]
    iterations: int
    node_log: list[str]
