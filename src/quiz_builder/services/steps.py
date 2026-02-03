"""
Pipeline step implementations.

Each step is a function that operates on PipelineState (dict).
Steps are composable and can be used in different pipelines.
"""

from typing import Any

from quiz_builder.services.generator import QuizGenerator
from quiz_builder.services.evaluator import QuizEvaluator
from quiz_builder.services.knowledge_bank import KnowledgeBank
from quiz_builder.models import Quiz, UserAnswer


PipelineState = dict[str, Any]


def retrieve_context_step(state: PipelineState) -> PipelineState:
    """
    Retrieve Wikipedia context for the topic (RAG step).
    
    Input state keys:
        - topic (str): Quiz topic
        - use_rag (bool, optional): Whether to use RAG (default: True)
    
    Output state keys:
        - context (str | None): Retrieved Wikipedia summary
    
    Args:
        state: Pipeline state
    
    Returns:
        PipelineState: State with added context
    
    Example:
        >>> state = {"topic": "Photosynthesis"}
        >>> state = retrieve_context_step(state)
        >>> print(state["context"])
    """
    topic = state.get("topic")
    use_rag = state.get("use_rag", True)
    
    if not topic:
        raise ValueError("State must contain 'topic' key")
    
    context = None
    if use_rag:
        kb = KnowledgeBank()
        context = kb.retrieve(topic)
    
    return {**state, "context": context}


def generate_quiz_step(state: PipelineState) -> PipelineState:
    """
    Generate quiz using LLM with CoT prompting.
    
    Input state keys:
        - topic (str): Quiz topic
        - context (str | None, optional): Wikipedia context
    
    Output state keys:
        - quiz (Quiz): Generated quiz
        - provider_used (str): Which provider was used
    
    Args:
        state: Pipeline state
    
    Returns:
        PipelineState: State with added quiz
    
    Example:
        >>> state = {"topic": "Photosynthesis", "context": "..."}
        >>> state = generate_quiz_step(state)
        >>> print(state["quiz"].topic)
    """
    topic = state.get("topic")
    context = state.get("context")
    
    if not topic:
        raise ValueError("State must contain 'topic' key")
    
    generator = QuizGenerator()
    quiz = generator.generate(topic, use_rag=False)  # Context already retrieved
    
    # Manually inject context if available (generator expects use_rag flag)
    # This is a workaround for the pipeline pattern
    if context:
        # Re-generate with context
        generator2 = QuizGenerator()
        from quiz_builder.utils import build_quiz_generation_prompt
        system_prompt, _ = build_quiz_generation_prompt(topic, context)
        quiz = generator2.provider.generate_quiz(topic, context, system_prompt)
    
    provider_used = generator.provider.provider_name
    
    return {
        **state,
        "quiz": quiz,
        "provider_used": provider_used,
    }


def validate_quiz_step(state: PipelineState) -> PipelineState:
    """
    Validate quiz structure (additional semantic validation).
    
    Input state keys:
        - quiz (Quiz): Generated quiz
    
    Output state keys:
        - is_valid (bool): Whether quiz is valid
        - validation_errors (list[str]): Any validation errors
    
    Args:
        state: Pipeline state
    
    Returns:
        PipelineState: State with validation results
    
    Example:
        >>> state = {"quiz": quiz}
        >>> state = validate_quiz_step(state)
        >>> if not state["is_valid"]:
        ...     print(state["validation_errors"])
    """
    from quiz_builder.utils import is_valid_quiz
    
    quiz = state.get("quiz")
    if not quiz:
        raise ValueError("State must contain 'quiz' key")
    
    is_valid, errors = is_valid_quiz(quiz)
    
    return {
        **state,
        "is_valid": is_valid,
        "validation_errors": errors,
    }


def evaluate_answers_step(state: PipelineState) -> PipelineState:
    """
    Evaluate user answers and generate explanations.
    
    Input state keys:
        - quiz (Quiz): The quiz
        - user_answers (list[UserAnswer]): User's answers
        - context (str | None, optional): Context for better explanations
    
    Output state keys:
        - quiz_result (QuizResult): Evaluation results
    
    Args:
        state: Pipeline state
    
    Returns:
        PipelineState: State with evaluation results
    
    Example:
        >>> state = {
        ...     "quiz": quiz,
        ...     "user_answers": [UserAnswer(...), ...],
        ... }
        >>> state = evaluate_answers_step(state)
        >>> result = state["quiz_result"]
        >>> print(f"Score: {result.score}/{result.total}")
    """
    quiz = state.get("quiz")
    user_answers = state.get("user_answers")
    context = state.get("context")
    
    if not quiz or not user_answers:
        raise ValueError("State must contain 'quiz' and 'user_answers' keys")
    
    evaluator = QuizEvaluator()
    quiz_result = evaluator.evaluate(
        quiz=quiz,
        user_answers=user_answers,
        generate_explanations=True,
        context=context,
    )
    
    return {**state, "quiz_result": quiz_result}
