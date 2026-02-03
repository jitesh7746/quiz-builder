"""
API routes for quiz operations.

Implements REST endpoints for quiz generation, submission, and history.
"""

import time
from datetime import datetime
from typing import List

from fastapi import APIRouter, HTTPException, Request, Query
from sqlmodel import select

from quiz_builder.api.schemas import (
    GenerateQuizRequest,
    GenerateQuizResponse,
    SubmitQuizRequest,
    SubmitQuizResponse,
    QuizHistoryItem,
    ListQuizzesResponse,
)
from quiz_builder.services import QuizGenerator, QuizEvaluator
from quiz_builder.database import get_session
from quiz_builder.models import QuizHistory, Quiz, UserAnswer


router = APIRouter(prefix="/api/v1", tags=["quiz"])


@router.post("/generate", response_model=GenerateQuizResponse)
async def generate_quiz(
    request: Request,
    quiz_request: GenerateQuizRequest,
):
    """
    Generate a new quiz on the given topic.
    
    This endpoint:
    1. Retrieves Wikipedia context (if use_rag=True)
    2. Generates quiz using LLM with CoT prompting
    3. Validates quiz structure
    4. Persists to database
    5. Returns quiz with ID
    
    Args:
        quiz_request: Generation request with topic and settings
    
    Returns:
        GenerateQuizResponse: Generated quiz with metadata
    
    Raises:
        HTTPException: If generation fails
    """
    start_time = time.time()
    
    try:
        # Generate quiz
        generator = QuizGenerator()
        quiz = generator.generate(
            topic=quiz_request.topic,
            use_rag=quiz_request.use_rag
        )
        
        provider_used = generator.provider.provider_name
        
        # Persist to database
        with get_session() as session:
            quiz_history = QuizHistory(
                topic=quiz.topic,
                difficulty=quiz.difficulty,
                quiz_data=quiz.model_dump_json(),
                provider_used=provider_used,
                created_at=datetime.utcnow(),
            )
            session.add(quiz_history)
            session.commit()
            session.refresh(quiz_history)
            quiz_id = quiz_history.id
        
        # Log for observability
        elapsed = time.time() - start_time
        request.state.llm_log = {
            "operation": "generate",
            "provider": provider_used,
            "topic": quiz_request.topic,
            "use_rag": quiz_request.use_rag,
            "elapsed": f"{elapsed:.2f}s",
            "request_id": request.state.request_id,
        }
        
        return GenerateQuizResponse(
            quiz_id=quiz_id,
            quiz=quiz,
            provider_used=provider_used,
            context_used=quiz_request.use_rag,
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate quiz: {str(e)}"
        )


@router.post("/submit", response_model=SubmitQuizResponse)
async def submit_quiz(
    request: Request,
    submission: SubmitQuizRequest,
):
    """
    Submit quiz answers for evaluation.
    
    This endpoint:
    1. Retrieves quiz from database
    2. Evaluates user answers
    3. Generates explanations for each question
    4. Updates database with results
    5. Returns evaluation with explanations
    
    Args:
        submission: Quiz submission with ID and answers
    
    Returns:
        SubmitQuizResponse: Evaluation results
    
    Raises:
        HTTPException: If quiz not found or evaluation fails
    """
    start_time = time.time()
    
    try:
        # Retrieve quiz from database
        with get_session() as session:
            quiz_history = session.get(QuizHistory, submission.quiz_id)
            if not quiz_history:
                raise HTTPException(
                    status_code=404,
                    detail=f"Quiz {submission.quiz_id} not found"
                )
            
            # Deserialize quiz
            quiz = Quiz.model_validate_json(quiz_history.quiz_data)
            
            # Evaluate answers
            evaluator = QuizEvaluator()
            result = evaluator.evaluate(
                quiz=quiz,
                user_answers=submission.answers,
                generate_explanations=True,
            )
            
            # Update database with results
            quiz_history.score = result.score
            quiz_history.user_answers = [ans.model_dump() for ans in submission.answers]
            quiz_history.submitted_at = datetime.utcnow()
            session.add(quiz_history)
            session.commit()
        
        # Log for observability
        elapsed = time.time() - start_time
        request.state.llm_log = {
            "operation": "evaluate",
            "quiz_id": submission.quiz_id,
            "score": f"{result.score}/{result.total}",
            "elapsed": f"{elapsed:.2f}s",
            "request_id": request.state.request_id,
        }
        
        return SubmitQuizResponse(result=result)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to evaluate quiz: {str(e)}"
        )


@router.get("/history", response_model=ListQuizzesResponse)
async def list_quiz_history(
    limit: int = Query(default=10, ge=1, le=100, description="Number of quizzes to return"),
    offset: int = Query(default=0, ge=0, description="Number of quizzes to skip"),
):
    """
    List quiz history.
    
    Returns paginated list of generated quizzes with their results.
    
    Args:
        limit: Maximum number of quizzes to return (default: 10, max: 100)
        offset: Number of quizzes to skip (for pagination)
    
    Returns:
        ListQuizzesResponse: List of quiz history items
    """
    try:
        with get_session() as session:
            # Get total count
            statement = select(QuizHistory)
            total = len(session.exec(statement).all())
            
            # Get paginated results
            statement = (
                select(QuizHistory)
                .order_by(QuizHistory.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
            quizzes = session.exec(statement).all()
            
            # Convert to response schema
            items = [
                QuizHistoryItem(
                    id=q.id,
                    topic=q.topic,
                    difficulty=q.difficulty,
                    score=q.score,
                    total_questions=q.total_questions,
                    provider_used=q.provider_used,
                    created_at=q.created_at.isoformat(),
                    submitted_at=q.submitted_at.isoformat() if q.submitted_at else None,
                )
                for q in quizzes
            ]
            
            return ListQuizzesResponse(quizzes=items, total=total)
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve history: {str(e)}"
        )


@router.get("/quiz/{quiz_id}")
async def get_quiz(quiz_id: int):
    """
    Get a specific quiz by ID.
    
    Args:
        quiz_id: Quiz database ID
    
    Returns:
        dict: Quiz data with metadata
    
    Raises:
        HTTPException: If quiz not found
    """
    try:
        with get_session() as session:
            quiz_history = session.get(QuizHistory, quiz_id)
            if not quiz_history:
                raise HTTPException(
                    status_code=404,
                    detail=f"Quiz {quiz_id} not found"
                )
            
            quiz = Quiz.model_validate_json(quiz_history.quiz_data)
            
            return {
                "id": quiz_history.id,
                "quiz": quiz.model_dump(),
                "topic": quiz_history.topic,
                "difficulty": quiz_history.difficulty,
                "provider_used": quiz_history.provider_used,
                "score": quiz_history.score,
                "total_questions": quiz_history.total_questions,
                "created_at": quiz_history.created_at.isoformat(),
                "submitted_at": quiz_history.submitted_at.isoformat() if quiz_history.submitted_at else None,
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve quiz: {str(e)}"
        )
