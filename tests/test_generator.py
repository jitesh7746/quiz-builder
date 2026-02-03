"""
Tests for quiz generator with golden dataset.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from quiz_builder.services import QuizGenerator
from quiz_builder.models import Quiz


# Load golden dataset
GOLDEN_DATASET_PATH = Path(__file__).parent / "golden_dataset.json"


def load_golden_dataset():
    """Load golden dataset for testing."""
    with open(GOLDEN_DATASET_PATH) as f:
        return json.load(f)


class TestQuizGenerator:
    """Test quiz generation with golden dataset."""
    
    @pytest.fixture
    def mock_provider(self):
        """Mock LLM provider for testing."""
        provider = MagicMock()
        provider.provider_name = "MockProvider"
        
        # Mock quiz generation
        def mock_generate_quiz(topic, context=None, system_prompt=None):
            return Quiz(
                topic=topic,
                difficulty="Medium",
                questions=[
                    {
                        "question": f"Test question {i+1} about {topic}?",
                        "options": [
                            {"label": "A", "text": "Option A"},
                            {"label": "B", "text": "Option B"},
                            {"label": "C", "text": "Option C"},
                            {"label": "D", "text": "Option D"},
                        ],
                        "correct_answer": "A",
                        "explanation": f"This is the explanation for question {i+1}."
                    }
                    for i in range(5)
                ]
            )
        
        provider.generate_quiz = mock_generate_quiz
        return provider
    
    def test_quiz_generation_basic(self, mock_provider):
        """Test basic quiz generation."""
        generator = QuizGenerator(provider=mock_provider)
        quiz = generator.generate("Test Topic", use_rag=False)
        
        assert quiz.topic == "Test Topic"
        assert len(quiz.questions) == 5
        assert quiz.difficulty in ["Easy", "Medium", "Hard"]
    
    @pytest.mark.parametrize("topic_data", load_golden_dataset())
    def test_quiz_generation_golden_dataset(self, topic_data, mock_provider):
        """Test quiz generation against golden dataset."""
        generator = QuizGenerator(provider=mock_provider)
        topic = topic_data["topic"]
        
        quiz = generator.generate(topic, use_rag=False)
        
        # Verify structure
        assert quiz.topic == topic
        assert len(quiz.questions) == topic_data["expected_question_count"]
        
        # Verify each question
        for question in quiz.questions:
            assert len(question.options) == 4
            assert question.correct_answer in ["A", "B", "C", "D"]
            labels = [opt.label for opt in question.options]
            assert sorted(labels) == ["A", "B", "C", "D"]
    
    def test_quiz_generation_with_rag(self, mock_provider):
        """Test quiz generation with RAG."""
        with patch("quiz_builder.services.generator.KnowledgeBank") as mock_kb:
            mock_kb.return_value.retrieve.return_value = "Test context from Wikipedia"
            
            generator = QuizGenerator(provider=mock_provider)
            quiz = generator.generate("Photosynthesis", use_rag=True)
            
            # Verify RAG was called
            mock_kb.return_value.retrieve.assert_called_once_with("Photosynthesis")
            assert len(quiz.questions) == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
