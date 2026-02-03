"""
LangGraph workflow definition for quiz generation.

This module defines the StateGraph that orchestrates the quiz generation
pipeline with research, generation, validation, and retry logic.
"""

import logging
from langgraph.graph import StateGraph, END
from quiz_builder.graph.state import QuizState
from quiz_builder.graph.nodes import (
    research_node,
    generator_node,
    validator_node,
    should_retry,
)

logger = logging.getLogger(__name__)


def create_quiz_workflow() -> StateGraph:
    """
    Create the LangGraph workflow for quiz generation.
    
    Workflow structure:
    1. START → research_node (fetch Wikipedia context)
    2. research_node → generator_node (generate quiz with LLM)
    3. generator_node → validator_node (check quality)
    4. validator_node → conditional:
       - If errors AND iterations < 3: → generator_node (retry)
       - Else: → END
    
    Returns:
        Compiled StateGraph ready for execution
        
    Example:
        >>> workflow = create_quiz_workflow()
        >>> result = workflow.invoke({"topic": "Photosynthesis"})
        >>> result["quiz"] is not None
        True
    """
    logger.info("[create_quiz_workflow] Building LangGraph workflow")
    
    # Initialize StateGraph with QuizState schema
    workflow = StateGraph(QuizState)
    
    # Add nodes
    workflow.add_node("research", research_node)
    workflow.add_node("generator", generator_node)
    workflow.add_node("validator", validator_node)
    
    # Define edges
    workflow.set_entry_point("research")  # Start with research
    workflow.add_edge("research", "generator")  # Research → Generator
    workflow.add_edge("generator", "validator")  # Generator → Validator
    
    # Conditional edge: retry or end
    workflow.add_conditional_edges(
        "validator",
        should_retry,  # Function that returns "generator" or "end"
        {
            "generator": "generator",  # Retry generation
            "end": END  # Terminate workflow
        }
    )
    
    logger.info("[create_quiz_workflow] Workflow graph constructed")
    print("📊 [WORKFLOW] LangGraph workflow initialized")
    print("   Nodes: research → generator → validator")
    print("   Retry logic: Up to 3 attempts with error feedback")
    
    # Compile and return
    return workflow.compile()
