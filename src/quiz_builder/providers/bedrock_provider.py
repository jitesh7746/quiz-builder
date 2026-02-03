"""
AWS Bedrock provider implementation using boto3.

Uses Claude 3.5 Sonnet via Bedrock Converse API with tool calling
for structured output.
"""

import os
import json
import asyncio
from typing import Any
import boto3
from botocore.exceptions import ClientError
from pydantic import ValidationError as PydanticValidationError

from quiz_builder.providers.base import LLMProvider, tracer
from quiz_builder.models import (
    Quiz,
    LLMResponseMalformed,
    LLMProviderError,
    BedrockThrottlingError,
)
from quiz_builder.utils.telemetry import add_span_attributes


class BedrockProvider(LLMProvider):
    """
    AWS Bedrock provider using Claude 3.5 Sonnet.
    
    This provider uses the Bedrock Converse API with tool calling
    to enforce the Quiz Pydantic schema.
    
    Strategy:
    - Model: anthropic.claude-3-5-sonnet-20240620-v1:0 (cross-region inference profile)
    - API: Converse API (supports tool use)
    - Auth: AWS credentials via boto3 (SSO profile or IAM)
    - Max tokens: 4096
    
    Attributes:
        client: boto3 bedrock-runtime client
        model_id: Bedrock model identifier
        region: AWS region
    """
    
    MODEL_ID = "anthropic.claude-3-5-sonnet-20240620-v1:0"
    MAX_TOKENS = 4096
    
    def __init__(
        self,
        profile_name: str | None = None,
        region_name: str | None = None,
    ):
        """
        Initialize Bedrock provider.
        
        Args:
            profile_name: AWS profile name (defaults to AWS_PROFILE env var)
            region_name: AWS region (defaults to AWS_REGION env var or us-east-1)
        
        Raises:
            LLMProviderError: If AWS credentials are invalid or Bedrock unavailable
        """
        profile_name = profile_name or os.getenv("AWS_PROFILE")
        region_name = region_name or os.getenv("AWS_REGION", "us-east-1")
        
        try:
            # Create boto3 session with profile
            if profile_name:
                session = boto3.Session(profile_name=profile_name)
            else:
                session = boto3.Session()
            
            # Initialize Bedrock runtime client
            self.client = session.client(
                service_name="bedrock-runtime",
                region_name=region_name
            )
            self.model_id = self.MODEL_ID
            self.region = region_name
            
        except Exception as e:
            raise LLMProviderError(
                f"Failed to initialize Bedrock client: {e}",
                provider="Bedrock",
                original_error=e
            )
    
    @property
    def provider_name(self) -> str:
        return "Bedrock"
    
    def generate_quiz(
        self,
        topic: str,
        context: str | None = None,
        system_prompt: str | None = None,
    ) -> Quiz:
        """
        Generate a structured quiz using Bedrock Converse API.
        
        Uses tool calling to enforce the Quiz schema. The LLM is instructed
        to use the 'generate_quiz' tool with the Quiz schema.
        
        Args:
            topic: Quiz topic
            context: RAG context (Wikipedia summary)
            system_prompt: System prompt (with CoT instructions)
        
        Returns:
            Quiz: Validated quiz object
        
        Raises:
            LLMResponseMalformed: If Quiz validation fails
            BedrockThrottlingError: If request is throttled
            LLMProviderError: If API call fails
        """
        with tracer.start_as_current_span("bedrock.generate_quiz") as span:
            span.set_attribute("llm.provider", "bedrock")
            span.set_attribute("llm.model", self.model_id)
            span.set_attribute("llm.topic", topic)
            span.set_attribute("llm.has_context", context is not None)
            
            try:
                # Build user message
                user_message = f"Generate a quiz on the topic: {topic}"
                if context:
                    user_message += f"\n\nContext (factual information):\n{context}"
                
                span.set_attribute("llm.prompt_length", len(user_message))
                
                # Define tool spec from Quiz schema
                tool_config = {
                    "tools": [{
                        "toolSpec": {
                            "name": "generate_quiz",
                            "description": "Generate a quiz with questions",
                            "inputSchema": {
                                "json": Quiz.model_json_schema()
                            }
                        }
                    }],
                    "toolChoice": {
                        "tool": {
                            "name": "generate_quiz"
                        }
                    }
                }
                
                # Call Bedrock Converse API
                response = self.client.converse(
                    modelId=self.model_id,
                    messages=[{
                        "role": "user",
                        "content": [{"text": user_message}]
                    }],
                    system=[{
                        "text": system_prompt or self._default_system_prompt()
                    }],
                    toolConfig=tool_config,
                    inferenceConfig={
                        "maxTokens": self.MAX_TOKENS,
                        "temperature": 0.7,
                    }
                )
                
                # Track token usage
                usage = response.get("usage", {})
                span.set_attribute("llm.input_tokens", usage.get("inputTokens", 0))
                span.set_attribute("llm.output_tokens", usage.get("outputTokens", 0))
                span.set_attribute("llm.total_tokens", usage.get("totalTokens", 0))
                
                # Extract tool use from response
                if "output" not in response or "message" not in response["output"]:
                    span.set_attribute("error", True)
                    raise LLMResponseMalformed("Bedrock response missing output/message")
                
                message = response["output"]["message"]
                if "content" not in message or len(message["content"]) == 0:
                    span.set_attribute("error", True)
                    raise LLMResponseMalformed("Bedrock response has no content")
                
                # Find tool use in content
                tool_use = None
                for content_block in message["content"]:
                    if "toolUse" in content_block:
                        tool_use = content_block["toolUse"]
                        break
                
                if not tool_use or "input" not in tool_use:
                    span.set_attribute("error", True)
                    raise LLMResponseMalformed("Bedrock response has no tool use")
                
                # Validate against Quiz schema
                quiz_data = tool_use["input"]
                quiz = Quiz.model_validate(quiz_data)
                
                span.set_attribute("llm.questions_generated", len(quiz.questions))
                span.set_attribute("success", True)
                
                return quiz
                
            except PydanticValidationError as e:
                # Quiz schema validation failed
                span.set_attribute("error", True)
                span.set_attribute("error.type", "validation")
                error_messages = [f"{err['loc']}: {err['msg']}" for err in e.errors()]
                raise LLMResponseMalformed(
                    "Bedrock returned invalid quiz structure",
                    validation_errors=error_messages
                )
            except ClientError as e:
                span.set_attribute("error", True)
                span.set_attribute("error.type", "api")
                error_code = e.response.get("Error", {}).get("Code", "")
                span.set_attribute("error.code", error_code)
                if error_code in ["ThrottlingException", "TooManyRequestsException"]:
                    raise BedrockThrottlingError(
                        f"Bedrock throttled request: {e}",
                        original_error=e
                    )
                raise LLMProviderError(
                    f"Bedrock API call failed: {e}",
                    provider="Bedrock",
                    original_error=e
                )
            except Exception as e:
                span.set_attribute("error", True)
                span.set_attribute("error.type", "unknown")
                raise LLMProviderError(
                    f"Bedrock API call failed: {e}",
                    provider="Bedrock",
                    original_error=e
                )
    
    async def agenerate_quiz(
        self,
        topic: str,
        context: str | None = None,
        system_prompt: str | None = None,
    ) -> Quiz:
        """
        Async version of generate_quiz using asyncio.to_thread.
        
        Runs sync boto3 call in thread pool to avoid blocking event loop.
        For true async, would need aioboto3, but this is sufficient for most cases.
        """
        # Run synchronous method in thread pool
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.generate_quiz,
            topic,
            context,
            system_prompt
        )
    
    def generate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: str | None = None,
    ) -> str:
        """
        Generate explanation for answer correctness.
        
        Uses Bedrock Converse API for simple text generation.
        
        Args:
            question: Question text
            correct_answer: Correct option text
            user_answer: User's selected option text
            context: Optional topic context
        
        Returns:
            str: Explanation (2-3 sentences)
        """
        try:
            is_correct = correct_answer == user_answer
            prompt = (
                f"Question: {question}\n"
                f"Correct answer: {correct_answer}\n"
                f"User selected: {user_answer}\n\n"
            )
            
            if is_correct:
                prompt += "Explain why this answer is correct (2-3 sentences)."
            else:
                prompt += (
                    "Explain why the user's answer is incorrect and "
                    "why the correct answer is right (2-3 sentences)."
                )
            
            if context:
                prompt += f"\n\nContext: {context}"
            
            # Call Converse API without tools
            response = self.client.converse(
                modelId=self.model_id,
                messages=[{
                    "role": "user",
                    "content": [{"text": prompt}]
                }],
                inferenceConfig={
                    "maxTokens": 500,
                    "temperature": 0.7,
                }
            )
            
            # Extract text from response
            message = response["output"]["message"]
            if "content" in message and len(message["content"]) > 0:
                return message["content"][0]["text"]
            
            raise LLMProviderError(
                "Bedrock returned empty explanation",
                provider="Bedrock"
            )
            
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")
            if error_code in ["ThrottlingException", "TooManyRequestsException"]:
                raise BedrockThrottlingError(
                    f"Bedrock throttled explanation request: {e}",
                    original_error=e
                )
            raise LLMProviderError(
                f"Failed to generate explanation: {e}",
                provider="Bedrock",
                original_error=e
            )
        except Exception as e:
            raise LLMProviderError(
                f"Failed to generate explanation: {e}",
                provider="Bedrock",
                original_error=e
            )
    
    async def agenerate_explanation(
        self,
        question: str,
        correct_answer: str,
        user_answer: str,
        context: str | None = None,
    ) -> str:
        """
        Async version of generate_explanation.
        
        Runs sync boto3 call in thread pool to avoid blocking event loop.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.generate_explanation,
            question,
            correct_answer,
            user_answer,
            context
        )
    
    def _default_system_prompt(self) -> str:
        """Default Chain-of-Thought system prompt."""
        return (
            "You are an expert quiz generator. Generate educational quizzes "
            "with accurate, well-researched questions.\n\n"
            "Instructions:\n"
            "1. First, think about the topic's difficulty level (Easy/Medium/Hard)\n"
            "2. Generate exactly 5 multiple-choice questions\n"
            "3. Each question must have exactly 4 options (A, B, C, D)\n"
            "4. Ensure only one option is correct\n"
            "5. Make questions challenging but fair\n"
            "6. Use the provided context (if any) to ensure factual accuracy\n\n"
            "Generate quizzes that are educational, accurate, and engaging."
        )
