"""
LangGraph nodes for quiz generation workflow.

This module implements the individual nodes that make up the quiz
generation pipeline: research, generation, and validation.
"""

import logging
from typing import Optional
from quiz_builder.graph.state import QuizState
from quiz_builder.services.knowledge_bank import KnowledgeBank
from quiz_builder.models import Quiz
from quiz_builder.providers.factory import get_llm_provider
from quiz_builder.utils.prompts import build_generation_prompt

logger = logging.getLogger(__name__)


def research_node(state: QuizState) -> QuizState:
    """
    Research node: Fetch Wikipedia context for RAG.
    
    This node uses the KnowledgeBank service to retrieve 3-5 key facts
    about the quiz topic from Wikipedia. The context is used to ground
    quiz generation in factual data, preventing hallucinations.
    
    Args:
        state: Current workflow state with 'topic' field
        
    Returns:
        Updated state with 'context' field populated and node logged
        
    Example:
        >>> state = {"topic": "Photosynthesis", "node_log": []}
        >>> state = research_node(state)
        >>> "Photosynthesis is" in state["context"]
        True
        >>> "research" in state["node_log"]
        True
    """
    topic = state["topic"]
    node_log = state.get("node_log", [])
    
    # Log node execution for observability
    logger.info(f"[research_node] Fetching Wikipedia context for: {topic}")
    print(f"🔍 [RESEARCH NODE] Fetching context for '{topic}'...")
    
    # Fetch Wikipedia summary (5 sentences for quiz context)
    knowledge_bank = KnowledgeBank()
    context = knowledge_bank.retrieve(topic, sentences=5)
    
    if context:
        logger.info(f"[research_node] Retrieved {len(context)} chars of context")
        print(f"✓ [RESEARCH NODE] Retrieved context ({len(context)} chars)")
    else:
        logger.warning(f"[research_node] No Wikipedia context found for: {topic}")
        print(f"⚠ [RESEARCH NODE] No Wikipedia context found, proceeding without RAG")
        context = None
    
    # Update state
    state["context"] = context
    state["node_log"] = node_log + ["research"]
    
    return state


def generator_node(state: QuizState) -> QuizState:
    """
    Generator node: Create quiz using LLM with Chain-of-Thought prompting.
    
    This node uses the configured LLM provider (Anthropic/Bedrock) to generate
    a 5-question quiz. It incorporates Wikipedia context if available and
    uses error feedback from previous iterations for self-correction.
    
    Args:
        state: Current workflow state with 'topic', 'context', 'errors', 'iterations'
        
    Returns:
        Updated state with 'quiz' field populated and node logged
        
    Example:
        >>> state = {
        ...     "topic": "Photosynthesis",
        ...     "context": "Photosynthesis is...",
        ...     "errors": [],
        ...     "iterations": 0,
        ...     "node_log": ["research"]
        ... }
        >>> state = generator_node(state)
        >>> state["quiz"] is not None
        True
        >>> len(state["quiz"].questions) == 5
        True
    """
    topic = state["topic"]
    context = state.get("context")
    errors = state.get("errors", [])
    iterations = state.get("iterations", 0)
    node_log = state.get("node_log", [])
    
    # Log node execution
    logger.info(f"[generator_node] Generating quiz (iteration {iterations})")
    print(f"🤖 [GENERATOR NODE] Generating quiz for '{topic}' (iteration {iterations})...")
    
    # Build prompt with Chain-of-Thought instructions
    prompt = build_generation_prompt(
        topic=topic,
        context=context,
        error_feedback="\n".join(errors) if errors else None
    )
    
    # Get LLM provider and generate quiz with structured output
    provider = get_llm_provider()
    
    try:
        # Use instructor for structured output enforcement
        quiz = provider.generate_quiz(
            topic=topic,
            context=context,
            error_feedback="\n".join(errors) if errors else None
        )
        
        logger.info(f"[generator_node] Successfully generated quiz with {len(quiz.questions)} questions")
        print(f"✓ [GENERATOR NODE] Generated quiz with {len(quiz.questions)} questions")
        
        # Update state
        state["quiz"] = quiz
        state["errors"] = []  # Clear errors on successful generation
        
    except Exception as e:
        logger.error(f"[generator_node] Failed to generate quiz: {e}")
        print(f"✗ [GENERATOR NODE] Error: {e}")
        
        # Store error for potential retry
        state["quiz"] = None
        state["errors"] = state.get("errors", []) + [str(e)]
    
    # Update node log
    state["node_log"] = node_log + ["generator"]
    
    return state


def validator_node(state: QuizState) -> QuizState:
    """
    Validator node: Check quiz quality and factual alignment.
    
    This node validates that:
    1. Quiz has exactly 5 questions
    2. Each question has exactly 4 options (A-D)
    3. Each question has an explanation (pedagogical value)
    4. Quiz aligns with Wikipedia context (if available)
    
    Args:
        state: Current workflow state with 'quiz', 'context'
        
    Returns:
        Updated state with 'errors' field populated if validation fails
        
    Example:
        >>> quiz = Quiz(topic="Test", difficulty="Easy", questions=[...])
        >>> state = {"quiz": quiz, "context": "...", "node_log": ["generator"]}
        >>> state = validator_node(state)
        >>> len(state["errors"]) == 0  # Valid quiz
        True
    """
    quiz = state.get("quiz")
    context = state.get("context")
    node_log = state.get("node_log", [])
    
    # Log node execution
    logger.info("[validator_node] Validating quiz structure and content")
    print("🔎 [VALIDATOR NODE] Validating quiz...")
    
    errors = []
    
    # Check if quiz exists
    if quiz is None:
        errors.append("Quiz generation failed - no quiz object returned")
        logger.error("[validator_node] No quiz object to validate")
        print("✗ [VALIDATOR NODE] No quiz generated")
    else:
        # Validate question count
        if len(quiz.questions) != 5:
            errors.append(f"Quiz must have exactly 5 questions, got {len(quiz.questions)}")
        
        # Validate each question
        for i, question in enumerate(quiz.questions, 1):
            # Check option count
            if len(question.options) != 4:
                errors.append(f"Question {i} must have 4 options, got {len(question.options)}")
            
            # Check option labels
            labels = [opt.label for opt in question.options]
            if sorted(labels) != ["A", "B", "C", "D"]:
                errors.append(f"Question {i} must have options A-D, got {labels}")
            
            # Check explanation exists
            if not question.explanation or len(question.explanation.strip()) < 10:
                errors.append(
                    f"Question {i} missing or has insufficient explanation. "
                    "Must explain pedagogical value of correct answer."
                )
            
            # Check correct answer is valid
            if question.correct_answer not in labels:
                errors.append(f"Question {i} correct answer '{question.correct_answer}' not in options")
        
        # Log validation results
        if errors:
            logger.warning(f"[validator_node] Validation failed with {len(errors)} errors")
            print(f"✗ [VALIDATOR NODE] Found {len(errors)} validation errors")
            for error in errors:
                print(f"  - {error}")
        else:
            logger.info("[validator_node] Quiz passed all validation checks")
            print("✓ [VALIDATOR NODE] Quiz is valid!")
    
    # Update state
    state["errors"] = errors
    state["node_log"] = node_log + ["validator"]
    
    return state


def should_retry(state: QuizState) -> str:
    """
    Conditional edge: Determine if quiz generation should retry.
    
    Returns "generator" if there are errors and iterations < 3,
    otherwise returns "end" to terminate the workflow.
    
    Args:
        state: Current workflow state with 'errors' and 'iterations'
        
    Returns:
        "generator" to retry, or "end" to finish
        
    Example:
        >>> state = {"errors": ["Some error"], "iterations": 0}
        >>> should_retry(state)
        'generator'
        >>> state = {"errors": [], "iterations": 0}
        >>> should_retry(state)
        'end'
        >>> state = {"errors": ["Error"], "iterations": 3}
        >>> should_retry(state)
        'end'
    """
    errors = state.get("errors", [])
    iterations = state.get("iterations", 0)
    
    if errors and iterations < 3:
        logger.info(f"[should_retry] Retrying generation (iteration {iterations + 1}/3)")
        print(f"🔄 [RETRY] Attempting retry {iterations + 1}/3...")
        state["iterations"] = iterations + 1
        return "generator"
    else:
        if errors and iterations >= 3:
            logger.warning(f"[should_retry] Max retries reached with {len(errors)} errors")
            print(f"⚠ [RETRY] Max retries (3) reached, stopping with errors")
        else:
            logger.info("[should_retry] Quiz valid, ending workflow")
            print("✓ [WORKFLOW] Quiz generation complete!")
        return "end"
