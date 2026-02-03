"""
SQLModel database models for quiz persistence.

Uses SQLModel (Pydantic + SQLAlchemy) for type-safe database operations.
"""

from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field, Column, Text


class QuizHistory(SQLModel, table=True):
    """
    Persistent storage for generated quizzes and their results.
    
    This table stores:
    - Generated quiz data (serialized JSON)
    - User submissions and scores
    - Timestamps for analytics
    
    Attributes:
        id: Primary key
        topic: Quiz topic (indexed for search)
        difficulty: Assessed difficulty level
        quiz_data: Full Quiz object serialized as JSON
        score: User's score (null if not submitted)
        total_questions: Always 5 for MVP
        user_answers: User's answers serialized as JSON (null if not submitted)
        provider_used: Which LLM provider generated this quiz
        created_at: When the quiz was generated
        submitted_at: When the user submitted answers (null if not submitted)
    """
    
    __tablename__ = "quiz_history"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    topic: str = Field(index=True, max_length=200)
    difficulty: str = Field(max_length=20)
    quiz_data: str = Field(sa_column=Column(Text))  # JSON serialized Quiz object
    score: Optional[int] = Field(default=None, ge=0, le=5)
    total_questions: int = Field(default=5)
    user_answers: Optional[str] = Field(default=None, sa_column=Column(Text))  # JSON serialized
    provider_used: str = Field(max_length=50)  # "Anthropic" or "Bedrock"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    submitted_at: Optional[datetime] = Field(default=None)
    
    class Config:
        """SQLModel configuration."""
        json_schema_extra = {
            "example": {
                "topic": "Photosynthesis",
                "difficulty": "Medium",
                "quiz_data": '{"topic": "Photosynthesis", ...}',
                "score": 4,
                "total_questions": 5,
                "provider_used": "Anthropic",
                "created_at": "2024-01-01T12:00:00",
                "submitted_at": "2024-01-01T12:05:00"
            }
        }
