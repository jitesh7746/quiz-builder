"""
API route schemas for request/response validation.

These schemas define the API contract separate from internal models.
"""

from typing import Optional
from pydantic import BaseModel, Field

from quiz_builder.models import Quiz, QuizResult, UserAnswer


# Request schemas
class GenerateQuizRequest(BaseModel):
    """Request to generate a quiz."""
    
    topic: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Quiz topic",
        examples=["Photosynthesis"]
    )
    use_rag: bool = Field(
        default=True,
        description="Whether to use RAG (Wikipedia) for factual accuracy"
    )


class SubmitQuizRequest(BaseModel):
    """Request to submit quiz answers for evaluation."""
    
    quiz_id: int = Field(..., description="Quiz ID from database")
    answers: list[UserAnswer] = Field(
        ...,
        min_length=5,
        max_length=5,
        description="User's 5 answers"
    )


# Response schemas
class GenerateQuizResponse(BaseModel):
    """Response from quiz generation."""
    
    quiz_id: int = Field(..., description="Database ID for this quiz")
    quiz: Quiz = Field(..., description="Generated quiz")
    provider_used: str = Field(..., description="LLM provider (Anthropic/Bedrock)")
    context_used: bool = Field(..., description="Whether RAG context was used")


class SubmitQuizResponse(BaseModel):
    """Response from quiz submission."""
    
    result: QuizResult = Field(..., description="Evaluation results with explanations")


class QuizHistoryItem(BaseModel):
    """Single quiz history item."""
    
    id: int
    topic: str
    difficulty: str
    score: Optional[int]
    total_questions: int
    provider_used: str
    created_at: str
    submitted_at: Optional[str]


class ListQuizzesResponse(BaseModel):
    """Response from listing quiz history."""
    
    quizzes: list[QuizHistoryItem]
    total: int
