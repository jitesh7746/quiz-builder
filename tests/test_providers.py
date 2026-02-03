"""
Tests for LLM provider abstraction and fallback logic.
"""

import pytest
from unittest.mock import patch, MagicMock
import os

from quiz_builder.providers import (
    get_llm_provider,
    get_provider_info,
    AnthropicProvider,
    BedrockProvider,
)
from quiz_builder.models import LLMProviderError, ConfigurationError


class TestProviderFactory:
    """Test provider factory and fallback logic."""
    
    def test_get_provider_with_anthropic_key(self):
        """Should return AnthropicProvider when ANTHROPIC_API_KEY is set."""
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}):
            with patch("quiz_builder.providers.anthropic_provider.Anthropic") as mock_anthropic:
                with patch("quiz_builder.providers.anthropic_provider.instructor.from_anthropic") as mock_instructor:
                    # Mock instructor to return a fake client
                    mock_instructor.return_value = MagicMock()
                    provider = get_llm_provider()
                    assert isinstance(provider, AnthropicProvider)
                    assert provider.provider_name == "Anthropic"
    
    def test_get_provider_fallback_to_bedrock(self):
        """Should fallback to Bedrock when Anthropic key is missing."""
        with patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "",
            "AWS_PROFILE": "test-profile"
        }, clear=True):
            with patch("quiz_builder.providers.bedrock_provider.boto3.Session"):
                provider = get_llm_provider()
                assert isinstance(provider, BedrockProvider)
                assert provider.provider_name == "Bedrock"
    
    def test_get_provider_info_anthropic(self):
        """Should return Anthropic info when key is configured."""
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}):
            info = get_provider_info()
            assert info["provider"] == "Anthropic"
            assert info["status"] == "available"
    
    def test_get_provider_info_bedrock(self):
        """Should return Bedrock info when AWS credentials available."""
        with patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "",
            "AWS_PROFILE": "test-profile",
            "AWS_REGION": "us-west-2"
        }, clear=True):
            info = get_provider_info()
            assert info["provider"] == "Bedrock"
            assert info["region"] == "us-west-2"


class TestAnthropicProvider:
    """Test Anthropic provider implementation."""
    
    def test_provider_initialization(self):
        """Should initialize with API key."""
        with patch("quiz_builder.providers.anthropic_provider.Anthropic") as mock_anthropic:
            with patch("quiz_builder.providers.anthropic_provider.instructor.from_anthropic") as mock_instructor:
                # Mock instructor to return a fake client
                mock_instructor.return_value = MagicMock()
                provider = AnthropicProvider(api_key="test-key")
                assert provider.provider_name == "Anthropic"
                assert provider.model == "claude-3-5-sonnet-20241022"
    
    def test_provider_initialization_missing_key(self):
        """Should raise error when API key is missing."""
        with pytest.raises(LLMProviderError):
            AnthropicProvider(api_key=None)


class TestBedrockProvider:
    """Test Bedrock provider implementation."""
    
    def test_provider_initialization(self):
        """Should initialize with AWS credentials."""
        with patch("quiz_builder.providers.bedrock_provider.boto3.Session"):
            provider = BedrockProvider(profile_name="test-profile")
            assert provider.provider_name == "Bedrock"
            assert "anthropic.claude" in provider.model_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
