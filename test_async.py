"""Quick test of async quiz generation."""
import asyncio
from quiz_builder.services import QuizGenerator


async def main():
    print("Testing async quiz generation...")
    generator = QuizGenerator()
    
    # Test async generation without RAG (faster)
    quiz = await generator.agenerate("Python Programming", use_rag=False)
    
    print(f"\n✓ Successfully generated quiz!")
    print(f"  Topic: {quiz.topic}")
    print(f"  Difficulty: {quiz.difficulty}")
    print(f"  Questions: {len(quiz.questions)}")
    
    return quiz


if __name__ == "__main__":
    quiz = asyncio.run(main())
    print("\n✅ Async implementation working!")
