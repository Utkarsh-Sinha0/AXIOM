"""
Tests for Gemini Client Wrapper.

TASK-5.2 validation tests.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.gemini_client import (
    GeminiClient,
    GeminiConfig,
    GeminiResponse,
    FunctionCall,
    GeminiError,
    get_gemini_client,
)


class TestGeminiConfig:
    """Test GeminiConfig dataclass."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = GeminiConfig()
        
        assert config.model == "gemini-3-pro"
        assert config.temperature == 0.2
        assert config.max_output_tokens == 4096
        assert config.max_retries == 3
        assert config.retry_delay_sec == 2.0
    
    def test_custom_config(self):
        """Test custom configuration."""
        config = GeminiConfig(
            model="gemini-2.0-pro",
            temperature=0.5,
            max_output_tokens=8192,
            max_retries=5,
        )
        
        assert config.model == "gemini-2.0-pro"
        assert config.temperature == 0.5
        assert config.max_output_tokens == 8192
        assert config.max_retries == 5


class TestFunctionCall:
    """Test FunctionCall dataclass."""
    
    def test_function_call_creation(self):
        """Test creating a function call."""
        fc = FunctionCall(
            name="test_tool",
            arguments={"param1": "value1", "param2": 42},
        )
        
        assert fc.name == "test_tool"
        assert fc.arguments["param1"] == "value1"
        assert fc.arguments["param2"] == 42


class TestGeminiResponse:
    """Test GeminiResponse dataclass."""
    
    def test_response_with_text(self):
        """Test response with text content."""
        response = GeminiResponse(
            text="Hello, world!",
            finish_reason="STOP",
        )
        
        assert response.text == "Hello, world!"
        assert not response.has_function_call
        assert response.function_call is None
    
    def test_response_with_function_call(self):
        """Test response with function call."""
        fc = FunctionCall(name="test_tool", arguments={"foo": "bar"})
        response = GeminiResponse(
            function_call=fc,
            finish_reason="FUNCTION_CALL",
        )
        
        assert response.has_function_call
        assert response.function_call.name == "test_tool"
    
    def test_response_usage_stats(self):
        """Test usage statistics."""
        response = GeminiResponse(
            text="Test",
            usage={
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
            },
        )
        
        assert response.usage["total_tokens"] == 150


class TestGeminiError:
    """Test GeminiError exception."""
    
    def test_error_creation(self):
        """Test creating Gemini error."""
        error = GeminiError("API failed", is_retryable=True)
        
        assert str(error) == "API failed"
        assert error.is_retryable is True
    
    def test_non_retryable_error(self):
        """Test non-retryable error."""
        error = GeminiError("Invalid API key", is_retryable=False)
        
        assert error.is_retryable is False


class TestGeminiClient:
    """Test GeminiClient class."""
    
    @pytest.fixture
    def mock_genai_client(self):
        """Create mock genai client."""
        with patch("app.agent.gemini_client.genai.Client") as mock:
            yield mock
    
    def test_client_creation(self, mock_genai_client):
        """Test client can be created."""
        client = GeminiClient(api_key="test-key")
        
        assert client is not None
        assert client.api_key == "test-key"
    
    def test_client_with_custom_config(self, mock_genai_client):
        """Test client with custom config."""
        config = GeminiConfig(model="gemini-2.0-pro")
        client = GeminiClient(api_key="test-key", config=config)
        
        assert client.config.model == "gemini-2.0-pro"
    
    def test_type_mapping(self, mock_genai_client):
        """Test JSON type to Gemini type mapping."""
        client = GeminiClient(api_key="test-key")
        
        from google.genai import types
        
        assert client._map_json_type_to_gemini("string") == types.Type.STRING
        assert client._map_json_type_to_gemini("number") == types.Type.NUMBER
        assert client._map_json_type_to_gemini("integer") == types.Type.INTEGER
        assert client._map_json_type_to_gemini("boolean") == types.Type.BOOLEAN
        assert client._map_json_type_to_gemini("array") == types.Type.ARRAY
        assert client._map_json_type_to_gemini("object") == types.Type.OBJECT
    
    def test_tool_conversion(self, mock_genai_client):
        """Test converting tool schemas to declarations."""
        client = GeminiClient(api_key="test-key")
        
        tools = [{
            "name": "test_tool",
            "description": "A test tool",
            "parameters": {
                "type": "object",
                "properties": {
                    "param1": {"type": "string", "description": "First param"},
                    "param2": {"type": "integer", "description": "Second param"},
                },
                "required": ["param1"],
            },
        }]
        
        declarations = client._convert_tools_to_declarations(tools)
        
        assert len(declarations) == 1
        assert len(declarations[0].function_declarations) == 1
        assert declarations[0].function_declarations[0].name == "test_tool"


class TestGeminiClientGenerate:
    """Test GeminiClient.generate method."""
    
    @pytest.fixture
    def mock_response(self):
        """Create mock Gemini response."""
        mock = MagicMock()
        mock.candidates = [MagicMock()]
        mock.candidates[0].finish_reason = "STOP"
        mock.candidates[0].content = MagicMock()
        mock.candidates[0].content.parts = [MagicMock()]
        mock.candidates[0].content.parts[0].text = "Generated response"
        mock.candidates[0].content.parts[0].function_call = None
        mock.usage_metadata = MagicMock()
        mock.usage_metadata.prompt_token_count = 100
        mock.usage_metadata.candidates_token_count = 50
        mock.usage_metadata.total_token_count = 150
        return mock
    
    @pytest.mark.asyncio
    async def test_generate_text_response(self, mock_response):
        """Test generating text response."""
        with patch("app.agent.gemini_client.genai.Client") as mock_genai:
            mock_genai.return_value.models.generate_content.return_value = mock_response
            
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                mock_thread.return_value = mock_response
                
                client = GeminiClient(api_key="test-key")
                response = await client.generate(
                    system_instruction="You are a test agent.",
                    messages=[{"role": "user", "content": "Hello"}],
                )
                
                assert response.text == "Generated response"
                assert not response.has_function_call
    
    @pytest.mark.asyncio
    async def test_generate_function_call(self, mock_response):
        """Test generating function call response."""
        # Modify mock to return function call
        mock_fc = MagicMock()
        mock_fc.name = "test_tool"
        mock_fc.args = {"param1": "value1"}
        mock_response.candidates[0].content.parts[0].function_call = mock_fc
        mock_response.candidates[0].content.parts[0].text = None
        
        with patch("app.agent.gemini_client.genai.Client") as mock_genai:
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                mock_thread.return_value = mock_response
                
                client = GeminiClient(api_key="test-key")
                response = await client.generate(
                    system_instruction="You are a test agent.",
                    messages=[{"role": "user", "content": "Call test_tool"}],
                    tools=[{
                        "name": "test_tool",
                        "description": "Test",
                        "parameters": {"type": "object", "properties": {}, "required": []},
                    }],
                )
                
                assert response.has_function_call
                assert response.function_call.name == "test_tool"
    
    @pytest.mark.asyncio
    async def test_generate_retry_on_rate_limit(self):
        """Test retry logic on rate limit error."""
        with patch("app.agent.gemini_client.genai.Client") as mock_genai:
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                # First call fails with rate limit, second succeeds
                mock_success = MagicMock()
                mock_success.candidates = [MagicMock()]
                mock_success.candidates[0].finish_reason = "STOP"
                mock_success.candidates[0].content = MagicMock()
                mock_success.candidates[0].content.parts = [MagicMock()]
                mock_success.candidates[0].content.parts[0].text = "Success"
                mock_success.candidates[0].content.parts[0].function_call = None
                mock_success.usage_metadata = None
                
                mock_thread.side_effect = [
                    Exception("rate limit exceeded"),
                    mock_success,
                ]
                
                with patch("asyncio.sleep", new_callable=AsyncMock):
                    client = GeminiClient(api_key="test-key")
                    response = await client.generate(
                        system_instruction="Test",
                        messages=[{"role": "user", "content": "Hello"}],
                    )
                    
                    assert response.text == "Success"
    
    @pytest.mark.asyncio
    async def test_generate_max_retries_exceeded(self):
        """Test error when max retries exceeded."""
        with patch("app.agent.gemini_client.genai.Client") as mock_genai:
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                mock_thread.side_effect = Exception("rate limit exceeded")
                
                with patch("asyncio.sleep", new_callable=AsyncMock):
                    client = GeminiClient(api_key="test-key")
                    
                    with pytest.raises(GeminiError):
                        await client.generate(
                            system_instruction="Test",
                            messages=[{"role": "user", "content": "Hello"}],
                        )


class TestGetGeminiClient:
    """Test get_gemini_client function."""
    
    def test_returns_singleton(self):
        """Test that get_gemini_client returns a singleton."""
        import app.agent.gemini_client as module
        
        # Reset singleton
        module._gemini_client = None
        
        client1 = get_gemini_client()
        client2 = get_gemini_client()
        
        assert client1 is client2
