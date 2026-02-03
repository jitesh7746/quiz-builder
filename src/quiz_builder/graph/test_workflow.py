"""
Test script for LangGraph-based quiz generation workflow.

Run this to test the new LangGraph implementation:
    python -m quiz_builder.graph.test_workflow
"""

from quiz_builder.graph import create_quiz_workflow


def test_quiz_generation():
    """Test quiz generation with LangGraph workflow."""
    print("=" * 60)
    print("Testing LangGraph Quiz Generation Workflow")
    print("=" * 60)
    
    # Create workflow
    workflow = create_quiz_workflow()
    
    # Test input
    initial_state = {
        "topic": "Photosynthesis",
        "errors": [],
        "iterations": 0,
        "node_log": []
    }
    
    print(f"\n📝 Input Topic: {initial_state['topic']}")
    print("\n" + "=" * 60)
    print("Starting Workflow Execution")
    print("=" * 60 + "\n")
    
    # Execute workflow
    try:
        result = workflow.invoke(initial_state)
        
        print("\n" + "=" * 60)
        print("Workflow Execution Complete")
        print("=" * 60)
        
        print(f"\n📊 Node Execution Log: {' → '.join(result['node_log'])}")
        print(f"🔄 Total Iterations: {result.get('iterations', 0)}")
        print(f"❌ Errors: {len(result.get('errors', []))}")
        
        if result.get('quiz'):
            quiz = result['quiz']
            print(f"\n✅ Quiz Generated Successfully!")
            print(f"   Topic: {quiz.topic}")
            print(f"   Difficulty: {quiz.difficulty}")
            print(f"   Questions: {len(quiz.questions)}")
            
            # Show first question as sample
            if quiz.questions:
                q = quiz.questions[0]
                print(f"\n📝 Sample Question:")
                print(f"   {q.question}")
                for opt in q.options:
                    marker = "✓" if opt.label == q.correct_answer else " "
                    print(f"   [{marker}] {opt.label}. {opt.text}")
                print(f"   💡 Explanation: {q.explanation[:100]}...")
        else:
            print(f"\n❌ Quiz Generation Failed")
            if result.get('errors'):
                print("   Errors:")
                for error in result['errors']:
                    print(f"   - {error}")
        
        print("\n" + "=" * 60)
        
    except Exception as e:
        print(f"\n❌ Workflow execution failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_quiz_generation()
