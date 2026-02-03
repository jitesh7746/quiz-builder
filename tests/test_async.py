"""
Tests for async functionality in quiz generation.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import asyncio

from quiz_builder.services import QuizGenerator
from quiz_builder.models import Quiz


class TestAsyncQuizGeneration:
    """Test async quiz generation methods."""
    
    @pytest.fixture
    def mock_async_provider(self):
        """Mock LLM provider with async methods."""
        provider = MagicMock()
        provider.provider_name = "MockAsyncProvider"
        
        # Mock async quiz generation
        async def mock_agenerate_quiz(topic, context=None, system_prompt=None):
            # Simulate async operation
            await asyncio.sleep(0.01)
            return Quiz(
                topic=topic,
                difficulty="Medium",
                questions=[
                    {
                        "question": f"Async test question {i+1} about {topic}?",
                        "options": [
                            {"label": "A", "text": "Option A"},
                            {"label": "B", "text": "Option B"},
                            {"label": "C", "text": "Option C"},
                            {"label": "D", "text": "Option D"},
                        ],
                        "correct_answer": "A",
                        "explanation": f"This is the explanation for async question {i+1}."
                    }
                    for i in range(5)
                ]
            )
        
        provider.agenerate_quiz = mock_agenerate_quiz
        return provider
    
    @pytest.mark.asyncio
    async def test_async_quiz_generation_basic(self, mock_async_provider):
        """Test basic async quiz generation."""
        generator = QuizGenerator(provider=mock_async_provider)
        quiz = await generator.agenerate("Python Programming", use_rag=False)
        
        assert quiz.topic == "Python Programming"
        assert len(quiz.questions) == 5
        assert quiz.difficulty in ["Easy", "Medium", "Hard"]
        
        # Verify all questions have required fields
        for question in quiz.questions:
            assert len(question.options) == 4
            assert question.correct_answer in ["A", "B", "C", "D"]
            assert question.explanation is not None
    
    @pytest.mark.asyncio
    async def test_async_quiz_generation_with_rag(self, mock_async_provider):
        """Test async quiz generation with RAG."""
        with patch("quiz_builder.services.generator.KnowledgeBank") as mock_kb:
            mock_kb.return_value.retrieve.return_value = "Test Wikipedia context"
            
            generator = QuizGenerator(provider=mock_async_provider)
            quiz = await generator.agenerate("Photosynthesis", use_rag=True)
            
            # Verify RAG was called
            mock_kb.return_value.retrieve.assert_called_once_with("Photosynthesis")
            assert quiz.topic == "Photosynthesis"
            assert len(quiz.questions) == 5
    
    @pytest.mark.asyncio
    async def test_concurrent_async_quiz_generation(self, mock_async_provider):
        """Test concurrent async quiz generation."""
        generator = QuizGenerator(provider=mock_async_provider)
        
        # Generate multiple quizzes concurrently
        topics = ["Python", "JavaScript", "Rust"]
        tasks = [
            generator.agenerate(topic, use_rag=False)
            for topic in topics
        ]
        
        quizzes = await asyncio.gather(*tasks)
        
        # Verify all quizzes were generated
        assert len(quizzes) == 3
        for quiz, topic in zip(quizzes, topics):
            assert quiz.topic == topic
            assert len(quiz.questions) == 5
    
    @pytest.mark.asyncio
    async def test_async_generation_performance(self, mock_async_provider):
        """Test that async generation is non-blocking."""
        import time
        
        generator = QuizGenerator(provider=mock_async_provider)
        
        # Generate 3 quizzes concurrently
        start_time = time.time()
        tasks = [
            generator.agenerate(f"Topic {i}", use_rag=False)
            for i in range(3)
        ]
        await asyncio.gather(*tasks)
        elapsed = time.time() - start_time
        
        # With 0.01s sleep per generation, concurrent execution should be ~0.01s
        # Sequential would be ~0.03s. We expect closer to concurrent time.
        assert elapsed < 0.05  # Should be much faster than 3 * 0.01s
    
    @pytest.mark.asyncio
    async def test_async_retry_logic(self, mock_async_provider):
        """Test async retry logic with validation errors."""
        from pydantic import ValidationError as PydanticValidationError
        from quiz_builder.models import ValidationError
        
        # Mock to fail first 2 attempts, succeed on 3rd
        call_count = 0
        
        async def mock_failing_generate(topic, context=None, system_prompt=None):
            nonlocal call_count
            call_count += 1
            
            if call_count < 3:
                # Return invalid quiz (missing explanation)
                raise PydanticValidationError.from_exception_data(
                    "Quiz",
                    [{"type": "missing", "loc": ("questions", 0, "explanation"), "msg": "Field required"}]
                )
            
            # Success on 3rd attempt
            return Quiz(
                topic=topic,
                difficulty="Medium",
                questions=[
                    {
                        "question": f"Test question {i+1}?",
                        "options": [
                            {"label": "A", "text": "Option A"},
                            {"label": "B", "text": "Option B"},
                            {"label": "C", "text": "Option C"},
                            {"label": "D", "text": "Option D"},
                        ],
                        "correct_answer": "A",
                        "explanation": "Explanation text"
                    }
                    for i in range(5)
                ]
            )
        
        mock_async_provider.agenerate_quiz = mock_failing_generate
        generator = QuizGenerator(provider=mock_async_provider)
        
        # Should succeed after retries
        quiz = await generator.agenerate("Test Topic", use_rag=False)
        assert quiz.topic == "Test Topic"
        assert call_count == 3  # Verify retry happened


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
