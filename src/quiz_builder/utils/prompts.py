"""
Chain-of-Thought prompts for quiz generation and evaluation.

These prompts are designed to improve LLM reasoning and output quality
by instructing the model to think step-by-step before generating content.
"""


# System prompt for quiz generation with Chain-of-Thought reasoning
QUIZ_GENERATION_SYSTEM_PROMPT = """You are an expert educational quiz generator. Your quizzes are accurate, challenging, and fair.

**Chain-of-Thought Instructions:**
1. First, analyze the topic and assess its difficulty level (Easy/Medium/Hard)
2. Consider what key concepts should be tested
3. Think about common misconceptions students have
4. Generate exactly 5 high-quality multiple-choice questions
5. Ensure each question has exactly 4 options (A, B, C, D)
6. Make sure only one option is definitively correct
7. Avoid ambiguous or trick questions

**Quality Standards:**
- Questions should be clear and unambiguous
- Options should be plausible (avoid obvious wrong answers)
- Use the provided context (if any) to ensure factual accuracy
- Test understanding, not just memorization
- Difficulty should match the assessed level

**Important:** If context is provided, use it as the primary source of truth to prevent hallucinations."""


# User prompt template for quiz generation
QUIZ_GENERATION_USER_PROMPT = """Generate a quiz on the topic: {topic}

{context_section}

Remember to:
1. Assess difficulty first (Easy/Medium/Hard)
2. Generate exactly 5 questions
3. Each question has 4 options (A-D)
4. Only one correct answer per question
5. Use the context provided to ensure accuracy"""


def build_quiz_generation_prompt(topic: str, context: str | None = None) -> tuple[str, str]:
    """
    Build system and user prompts for quiz generation.
    
    Args:
        topic: Quiz topic (e.g., "Photosynthesis")
        context: Optional RAG context (Wikipedia summary)
    
    Returns:
        tuple[str, str]: (system_prompt, user_prompt)
    
    Example:
        >>> system, user = build_quiz_generation_prompt(
        ...     "Photosynthesis",
        ...     context="Photosynthesis is..."
        ... )
    """
    context_section = ""
    if context:
        context_section = f"""
**Context (Factual Information from Wikipedia):**
{context}

Use this context as the primary source for quiz questions to ensure factual accuracy.
"""
    
    user_prompt = QUIZ_GENERATION_USER_PROMPT.format(
        topic=topic,
        context_section=context_section.strip()
    )
    
    return QUIZ_GENERATION_SYSTEM_PROMPT, user_prompt


# Prompt for explanation generation
EXPLANATION_PROMPT_TEMPLATE = """Question: {question}

Correct answer: {correct_answer}
User selected: {user_answer}

{context_section}

{instruction}"""


def build_explanation_prompt(
    question: str,
    correct_answer: str,
    user_answer: str,
    context: str | None = None,
) -> str:
    """
    Build prompt for generating answer explanations.
    
    Args:
        question: Question text
        correct_answer: Correct option text
        user_answer: User's selected option text
        context: Optional topic context
    
    Returns:
        str: Explanation prompt
    
    Example:
        >>> prompt = build_explanation_prompt(
        ...     "What is photosynthesis?",
        ...     "Process plants use to make food",
        ...     "Process animals use to breathe"
        ... )
    """
    is_correct = correct_answer == user_answer
    
    if is_correct:
        instruction = (
            "Explain why this answer is correct in 2-3 clear sentences. "
            "Focus on the key concept that makes this answer right."
        )
    else:
        instruction = (
            "In 2-3 clear sentences, explain:\n"
            "1. Why the user's answer is incorrect\n"
            "2. Why the correct answer is right\n"
            "Be educational and constructive, not judgmental."
        )
    
    context_section = ""
    if context:
        context_section = f"Context: {context}\n\n"
    
    return EXPLANATION_PROMPT_TEMPLATE.format(
        question=question,
        correct_answer=correct_answer,
        user_answer=user_answer,
        context_section=context_section,
        instruction=instruction
    )


# Retry prompt template for self-correction
RETRY_PROMPT_TEMPLATE = """Your previous quiz generation attempt had validation errors:

{validation_errors}

Please fix these issues and generate a valid quiz that:
1. Has exactly 5 questions
2. Each question has exactly 4 options labeled A, B, C, D
3. Each question has a correct_answer field matching one of the option labels
4. All required fields are present

Generate the corrected quiz now."""


def build_retry_prompt(validation_errors: list[str]) -> str:
    """
    Build prompt for self-correction retry.
    
    This prompt includes detailed validation errors from the previous
    attempt to guide the LLM toward generating valid output.
    
    Args:
        validation_errors: List of Pydantic validation error messages
    
    Returns:
        str: Retry prompt with error details
    
    Example:
        >>> errors = ["questions: field required", "difficulty: invalid value"]
        >>> prompt = build_retry_prompt(errors)
    """
    error_list = "\n".join(f"- {error}" for error in validation_errors)
    return RETRY_PROMPT_TEMPLATE.format(validation_errors=error_list)
