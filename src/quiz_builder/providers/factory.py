"""
Provider factory with automatic fallback logic.

This module implements the Factory pattern to instantiate the correct
LLM provider based on available credentials, with Anthropic as primary
and AWS Bedrock as fallback.
"""

import os
from quiz_builder.providers.base import LLMProvider
from quiz_builder.providers.anthropic_provider import AnthropicProvider
from quiz_builder.providers.bedrock_provider import BedrockProvider
from quiz_builder.models import ConfigurationError, LLMProviderError


def get_llm_provider() -> LLMProvider:
    """
    Factory function to get LLM provider with automatic fallback.
    
    Provider selection logic:
    1. Check ANTHROPIC_API_KEY environment variable
       - If set and valid → return AnthropicProvider
    2. Fallback to AWS Bedrock
       - Check AWS_PROFILE environment variable
       - Use boto3 default credential chain
       - Return BedrockProvider
    
    Returns:
        LLMProvider: Configured provider (Anthropic or Bedrock)
    
    Raises:
        ConfigurationError: If no valid credentials available
    
    Example:
        >>> provider = get_llm_provider()
        >>> quiz = provider.generate_quiz("Photosynthesis")
    
    Note:
        This function is used throughout the application to ensure
        consistent provider selection. The provider choice is transparent
        to the caller.
    """
    # Try Anthropic first (primary)
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    if anthropic_key and anthropic_key != "your_anthropic_key_here":
        try:
            provider = AnthropicProvider(api_key=anthropic_key)
            return provider
        except LLMProviderError:
            # Anthropic failed, continue to fallback
            pass
    
    # Fallback to Bedrock
    try:
        aws_profile = os.getenv("AWS_PROFILE")
        aws_region = os.getenv("AWS_REGION", "us-east-1")
        provider = BedrockProvider(
            profile_name=aws_profile,
            region_name=aws_region
        )
        return provider
    except LLMProviderError as e:
        # Bedrock also failed
        raise ConfigurationError(
            "No valid LLM provider available. "
            "Please configure ANTHROPIC_API_KEY or AWS credentials. "
            f"Last error: {e}"
        )


def get_provider_info() -> dict[str, str]:
    """
    Get information about the active provider without instantiating it.
    
    This is useful for health checks and observability.
    
    Returns:
        dict: Provider info with keys:
            - provider: "Anthropic" or "Bedrock"
            - status: "available" or "unavailable"
            - details: Additional info
    
    Example:
        >>> info = get_provider_info()
        >>> print(f"Active provider: {info['provider']}")
    """
    # Check Anthropic
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    if anthropic_key and anthropic_key != "your_anthropic_key_here":
        return {
            "provider": "Anthropic",
            "status": "available",
            # Respect ANTHROPIC_MODEL env override if set, otherwise show default
            "model": os.getenv("ANTHROPIC_MODEL", AnthropicProvider.MODEL),
            "details": "Using Anthropic direct API"
        }
    
    # Check Bedrock
    aws_profile = os.getenv("AWS_PROFILE")
    aws_region = os.getenv("AWS_REGION", "us-east-1")
    if aws_profile or os.getenv("AWS_ACCESS_KEY_ID"):
        return {
            "provider": "Bedrock",
            "status": "available",
            "model": BedrockProvider.MODEL_ID,
            "region": aws_region,
            "details": f"Using AWS Bedrock in {aws_region}"
        }
    
    # No provider available
    return {
        "provider": "None",
        "status": "unavailable",
        "details": "No ANTHROPIC_API_KEY or AWS credentials configured"
    }
