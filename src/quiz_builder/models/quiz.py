"""
Pydantic models for quiz data structures.

These schemas enforce structured output from LLMs and provide
type-safe data validation throughout the application.
"""

from typing import Literal
from pydantic import BaseModel, Field, field_validator


class Option(BaseModel):
    """A single multiple-choice option.
    
    Attributes:
        label: The option identifier (A, B, C, or D)
        text: The option content
    """
    label: Literal["A", "B", "C", "D"] = Field(
        ..., 
        description="Option label (A, B, C, or D)"
    )
    text: str = Field(
        ..., 
        min_length=1,
        max_length=500,
        description="The option text"
    )


class Question(BaseModel):
    """A single quiz question with multiple-choice options.
    
    Attributes:
        question: The question text
        options: List of 4 options (A-D)
        correct_answer: The correct option label
        explanation: Why the correct answer is correct (optional, for evaluator)
    """
    question: str = Field(
        ..., 
        min_length=10,
        max_length=1000,
        description="The question text"
    )
    options: list[Option] = Field(
        ..., 
        min_length=4,
        max_length=4,
        description="Exactly 4 options (A-D)"
    )
    correct_answer: Literal["A", "B", "C", "D"] = Field(
        ...,
        description="The correct option label"
    )
    explanation: str = Field(
        ...,
        min_length=10,
        max_length=500,
        description="Explanation of why the answer is correct (pedagogical reasoning)"
    )
    
    @field_validator("options")
    @classmethod
    def validate_option_labels(cls, options: list[Option]) -> list[Option]:
        """Ensure options have unique labels A, B, C, D."""
        labels = [opt.label for opt in options]
        expected = ["A", "B", "C", "D"]
        if sorted(labels) != expected:
            raise ValueError(f"Options must have labels A, B, C, D. Got: {labels}")
        return options
    
    @field_validator("correct_answer")
    @classmethod
    def validate_correct_answer_exists(cls, correct_answer: str, info) -> str:
        """Ensure correct_answer matches one of the option labels."""
        if "options" in info.data:
            labels = [opt.label for opt in info.data["options"]]
            if correct_answer not in labels:
                raise ValueError(
                    f"correct_answer '{correct_answer}' not in options: {labels}"
                )
        return correct_answer


class Quiz(BaseModel):
    """A complete quiz with metadata and questions.
    
    This is the primary schema enforced during LLM generation and
    validated by the LangGraph validator_node.
    
    Attributes:
        topic: The quiz topic/subject
        difficulty: Assessed difficulty level (via Chain-of-Thought)
        questions: List of exactly 5 questions with explanations
    """
    topic: str = Field(
        ..., 
        min_length=1,
        max_length=200,
        description="The quiz topic"
    )
    difficulty: Literal["Easy", "Medium", "Hard"] = Field(
        ...,
        description="Difficulty level (assessed via Chain-of-Thought)"
    )
    questions: list[Question] = Field(
        ..., 
        min_length=5,
        max_length=5,
        description="Exactly 5 questions"
    )
    
    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "example": {
                "topic": "Photosynthesis",
                "difficulty": "Medium",
                "questions": [
                    {
                        "question": "What is the primary pigment in photosynthesis?",
                        "options": [
                            {"label": "A", "text": "Chlorophyll"},
                            {"label": "B", "text": "Carotene"},
                            {"label": "C", "text": "Xanthophyll"},
                            {"label": "D", "text": "Anthocyanin"}
                        ],
                        "correct_answer": "A",
                        "explanation": "Chlorophyll is the green pigment that captures light energy."
                    }
                ]
            }
        }


class UserAnswer(BaseModel):
    """User's answer to a single question.
    
    Attributes:
        question_index: Zero-based index of the question
        selected_answer: The option label the user selected
    """
    question_index: int = Field(
        ..., 
        ge=0, 
        le=4,
        description="Question index (0-4)"
    )
    selected_answer: Literal["A", "B", "C", "D"] = Field(
        ...,
        description="The selected option label"
    )


class QuizSubmission(BaseModel):
    """User's submission for quiz evaluation.
    
    Attributes:
        quiz_id: Reference to the generated quiz (from database)
        answers: List of user answers
    """
    quiz_id: int = Field(..., description="Quiz ID from database")
    answers: list[UserAnswer] = Field(
        ..., 
        min_length=5,
        max_length=5,
        description="Exactly 5 answers"
    )


class QuizResult(BaseModel):
    """Evaluation result after quiz submission.
    
    Attributes:
        quiz_id: Reference to the quiz
        score: Number of correct answers (0-5)
        total: Total number of questions (always 5)
        percentage: Score as percentage
        details: Per-question evaluation details
    """
    quiz_id: int
    score: int = Field(..., ge=0, le=5)
    total: int = Field(default=5)
    percentage: float = Field(..., ge=0, le=100)
    details: list["QuestionResult"]


class QuestionResult(BaseModel):
    """Evaluation result for a single question.
    
    Attributes:
        question_index: Zero-based question index
        question_text: The question text
        user_answer: User's selected option
        correct_answer: The correct option
        is_correct: Whether user answered correctly
        explanation: Why the correct answer is correct
    """
    question_index: int
    question_text: str
    user_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str
