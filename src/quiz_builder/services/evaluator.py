"""
Quiz Evaluator Service for scoring and explanation generation.

This service evaluates user submissions and provides detailed feedback
using LLM-generated explanations.
"""

from typing import Optional
from datetime import datetime

from quiz_builder.models import (
    Quiz,
    QuizSubmission,
    QuizResult,
    QuestionResult,
    UserAnswer,
)
from quiz_builder.providers import LLMProvider, get_llm_provider
from quiz_builder.utils import build_explanation_prompt


class QuizEvaluator:
    """
    Quiz evaluation service with explanation generation.
    
    This service:
    1. Compares user answers to correct answers
    2. Calculates score and percentage
    3. Generates LLM-powered explanations for each question
    4. Returns detailed evaluation results
    
    The evaluator uses the LLM to provide educational feedback,
    explaining why answers are correct or incorrect.
    
    Attributes:
        provider: LLM provider for explanation generation
    
    Usage:
        >>> evaluator = QuizEvaluator()
        >>> result = evaluator.evaluate(quiz, user_answers)
        >>> print(f"Score: {result.score}/{result.total}")
    """
    
    def __init__(self, provider: Optional[LLMProvider] = None):
        """
        Initialize QuizEvaluator.
        
        Args:
            provider: LLM provider (defaults to auto-selected via factory)
        """
        self.provider = provider or get_llm_provider()
    
    def evaluate(
        self,
        quiz: Quiz,
        user_answers: list[UserAnswer],
        generate_explanations: bool = True,
        context: Optional[str] = None,
    ) -> QuizResult:
        """
        Evaluate user's quiz submission.
        
        This method:
        1. Validates that all questions are answered
        2. Compares answers to correct answers
        3. Calculates score
        4. Generates explanations using LLM
        5. Returns detailed results
        
        Args:
            quiz: The quiz that was completed
            user_answers: User's answers (list of 5 UserAnswer objects)
            generate_explanations: Whether to generate LLM explanations (default: True)
            context: Optional context for better explanations
        
        Returns:
            QuizResult: Complete evaluation with score and explanations
        
        Raises:
            ValueError: If user_answers doesn't match quiz structure
        
        Example:
            >>> quiz = generator.generate("Photosynthesis")
            >>> user_answers = [
            ...     UserAnswer(question_index=0, selected_answer="A"),
            ...     UserAnswer(question_index=1, selected_answer="B"),
            ...     # ... 3 more answers
            ... ]
            >>> result = evaluator.evaluate(quiz, user_answers)
            >>> for detail in result.details:
            ...     print(f"Q{detail.question_index + 1}: {detail.explanation}")
        """
        # Validate input
        if len(user_answers) != len(quiz.questions):
            raise ValueError(
                f"Expected {len(quiz.questions)} answers, got {len(user_answers)}"
            )
        
        # Sort user answers by question index
        user_answers_sorted = sorted(user_answers, key=lambda a: a.question_index)
        
        # Evaluate each question
        question_results: list[QuestionResult] = []
        correct_count = 0
        
        for user_answer in user_answers_sorted:
            idx = user_answer.question_index
            question = quiz.questions[idx]
            
            # Check correctness
            is_correct = user_answer.selected_answer == question.correct_answer
            if is_correct:
                correct_count += 1
            
            # Get option texts
            user_option = next(
                opt for opt in question.options
                if opt.label == user_answer.selected_answer
            )
            correct_option = next(
                opt for opt in question.options
                if opt.label == question.correct_answer
            )
            
            # Generate explanation
            explanation = ""
            if generate_explanations:
                explanation = self._generate_explanation(
                    question.question,
                    correct_option.text,
                    user_option.text,
                    context,
                )
            
            # Create question result
            question_results.append(
                QuestionResult(
                    question_index=idx,
                    question_text=question.question,
                    user_answer=user_option.text,
                    correct_answer=correct_option.text,
                    is_correct=is_correct,
                    explanation=explanation,
                )
            )
        
        # Calculate percentage
        percentage = (correct_count / len(quiz.questions)) * 100
        
        # Create quiz result
        return QuizResult(
            quiz_id=0,  # Will be set by caller if persisting to database
            score=correct_count,
            total=len(quiz.questions),
            percentage=round(percentage, 1),
            details=question_results,
        )
    
    def _generate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: Optional[str] = None,
    ) -> str:
        """
        Generate explanation using LLM.
        
        Args:
            question: Question text
            correct_answer: Correct answer text
            user_answer: User's answer text
            context: Optional topic context
        
        Returns:
            str: Generated explanation (2-3 sentences)
        """
        try:
            explanation = self.provider.generate_explanation(
                question=question,
                correct_answer=correct_answer,
                user_answer=user_answer,
                context=context,
            )
            return explanation
        except Exception as e:
            # Fallback if explanation generation fails
            is_correct = correct_answer == user_answer
            if is_correct:
                return f"Correct! {correct_answer} is the right answer."
            else:
                return (
                    f"Incorrect. The correct answer is: {correct_answer}. "
                    f"You selected: {user_answer}."
                )
    
    def calculate_score_only(
        self,
        quiz: Quiz,
        user_answers: list[UserAnswer],
    ) -> tuple[int, int, float]:
        """
        Calculate score without generating explanations.
        
        This is faster than full evaluation when explanations aren't needed.
        
        Args:
            quiz: The quiz
            user_answers: User's answers
        
        Returns:
            tuple[int, int, float]: (correct_count, total, percentage)
        
        Example:
            >>> correct, total, pct = evaluator.calculate_score_only(quiz, answers)
            >>> print(f"{correct}/{total} = {pct}%")
        """
        correct_count = 0
        
        for user_answer in user_answers:
            idx = user_answer.question_index
            question = quiz.questions[idx]
            
            if user_answer.selected_answer == question.correct_answer:
                correct_count += 1
        
        total = len(quiz.questions)
        percentage = (correct_count / total) * 100
        
        return correct_count, total, round(percentage, 1)
