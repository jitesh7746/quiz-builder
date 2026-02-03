"""
Sequential pipeline architecture with LangGraph-compatible state pattern.

This module implements a simple pipeline that can be easily upgraded to
LangGraph in the future. Each step operates on a shared state dictionary.
"""

from typing import Any, Callable, Protocol
from dataclasses import dataclass, field

from quiz_builder.models import Quiz, QuizResult, UserAnswer


# LangGraph-compatible state type
PipelineState = dict[str, Any]


class PipelineStep(Protocol):
    """
    Protocol for pipeline steps.
    
    Each step is a function that receives state and returns updated state.
    This pattern is compatible with LangGraph nodes.
    """
    
    def __call__(self, state: PipelineState) -> PipelineState:
        """Execute the step and return updated state."""
        ...


@dataclass
class Pipeline:
    """
    Sequential pipeline executor.
    
    This pipeline executes steps in sequence, passing state between them.
    The state dict accumulates results, making it easy to upgrade to
    LangGraph StateGraph later.
    
    Migration Path to LangGraph:
    1. Convert steps to graph nodes: `graph.add_node("step_name", step_fn)`
    2. Add edges between nodes: `graph.add_edge("step1", "step2")`
    3. Replace Pipeline.run() with graph.invoke()
    4. Add conditional edges for retry logic
    
    Attributes:
        steps: List of pipeline steps
        state: Current pipeline state
    
    Usage:
        >>> pipeline = Pipeline(steps=[retrieve_step, generate_step])
        >>> result = pipeline.run({"topic": "Photosynthesis"})
    """
    
    steps: list[tuple[str, Callable[[PipelineState], PipelineState]]] = field(
        default_factory=list
    )
    
    def add_step(
        self,
        name: str,
        step_fn: Callable[[PipelineState], PipelineState],
    ) -> "Pipeline":
        """
        Add a step to the pipeline.
        
        Args:
            name: Step name (for logging/debugging)
            step_fn: Function that processes state
        
        Returns:
            self: For method chaining
        
        Example:
            >>> pipeline = Pipeline()
            >>> pipeline.add_step("retrieve", retrieve_context_step)
            >>> pipeline.add_step("generate", generate_quiz_step)
        """
        self.steps.append((name, step_fn))
        return self
    
    def run(self, initial_state: PipelineState) -> PipelineState:
        """
        Execute the pipeline with initial state.
        
        Each step receives the state from the previous step and returns
        updated state. The final state contains all accumulated results.
        
        Args:
            initial_state: Initial state dict
        
        Returns:
            PipelineState: Final state after all steps
        
        Example:
            >>> state = pipeline.run({"topic": "Photosynthesis"})
            >>> quiz = state["quiz"]
            >>> print(f"Generated quiz: {quiz.topic}")
        """
        state = initial_state.copy()
        
        for step_name, step_fn in self.steps:
            # Execute step
            state = step_fn(state)
            
            # Track execution
            if "_execution_log" not in state:
                state["_execution_log"] = []
            state["_execution_log"].append(step_name)
        
        return state


def create_quiz_generation_pipeline() -> Pipeline:
    """
    Create standard quiz generation pipeline.
    
    Pipeline steps:
    1. RetrieveContext: Fetch Wikipedia context (RAG)
    2. GenerateQuiz: Generate quiz with LLM + CoT
    3. ValidateQuiz: Ensure quiz is valid
    
    Returns:
        Pipeline: Configured pipeline
    
    Example:
        >>> from quiz_builder.services.pipeline import create_quiz_generation_pipeline
        >>> pipeline = create_quiz_generation_pipeline()
        >>> result = pipeline.run({"topic": "Photosynthesis"})
        >>> quiz = result["quiz"]
    """
    from quiz_builder.services.steps import (
        retrieve_context_step,
        generate_quiz_step,
        validate_quiz_step,
    )
    
    pipeline = Pipeline()
    pipeline.add_step("retrieve_context", retrieve_context_step)
    pipeline.add_step("generate_quiz", generate_quiz_step)
    pipeline.add_step("validate_quiz", validate_quiz_step)
    
    return pipeline


def create_quiz_evaluation_pipeline() -> Pipeline:
    """
    Create standard quiz evaluation pipeline.
    
    Pipeline steps:
    1. EvaluateAnswers: Score user answers
    2. GenerateExplanations: Create explanations
    3. PersistResults: Save to database (optional)
    
    Returns:
        Pipeline: Configured pipeline
    
    Example:
        >>> pipeline = create_quiz_evaluation_pipeline()
        >>> result = pipeline.run({
        ...     "quiz": quiz,
        ...     "user_answers": answers,
        ... })
        >>> quiz_result = result["quiz_result"]
    """
    from quiz_builder.services.steps import (
        evaluate_answers_step,
    )
    
    pipeline = Pipeline()
    pipeline.add_step("evaluate_answers", evaluate_answers_step)
    
    return pipeline
