"""
AXIOM Urban V2.0 - Gemini Client Wrapper

Async wrapper for Google Gemini 3 with function calling support.
Uses the new google-genai SDK (not deprecated google-generativeai).
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class FunctionCall:
    """Represents a function call from Gemini."""
    
    name: str
    arguments: dict[str, Any]


@dataclass
class GeminiResponse:
    """Response from Gemini API."""
    
    text: Optional[str] = None
    function_call: Optional[FunctionCall] = None
    finish_reason: str = ""
    usage: dict[str, int] = field(default_factory=dict)
    
    @property
    def has_function_call(self) -> bool:
        """Check if response contains a function call."""
        return self.function_call is not None


@dataclass
class GeminiConfig:
    """Configuration for Gemini client."""
    
    model: str = "gemini-3-pro"
    temperature: float = 0.2
    max_output_tokens: int = 4096
    max_retries: int = 3
    retry_delay_sec: float = 2.0


class GeminiError(Exception):
    """Exception raised for Gemini API errors."""
    
    def __init__(self, message: str, is_retryable: bool = False):
        super().__init__(message)
        self.is_retryable = is_retryable


class GeminiClient:
    """
    Async client for Google Gemini 2.0 API.
    
    Supports function calling for agent tool orchestration.
    
    Usage:
        client = GeminiClient(api_key="...")
        response = await client.generate(
            system_instruction="You are a traffic analyst.",
            messages=[{"role": "user", "content": "Analyze this corridor"}],
            tools=[{...}]
        )
        
        if response.function_call:
            # Execute the function
            result = await execute_tool(response.function_call)
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        config: Optional[GeminiConfig] = None,
    ):
        """
        Initialize Gemini client.
        
        Args:
            api_key: Gemini API key (default from settings)
            config: Client configuration
        """
        settings = get_settings()
        if api_key:
            self._api_keys = [api_key]
        else:
            self._api_keys = settings.gemini_api_key_list

        self.api_key = self._api_keys[0] if self._api_keys else ""
        resolved_model = settings.gemini_model if settings.gemini_model else None
        self.config = config or GeminiConfig(model=resolved_model or GeminiConfig().model)
        self._clients: dict[str, genai.Client] = {}
        self._key_index = 0
        self._key_lock = asyncio.Lock()

    async def _next_key(self) -> str:
        """Return the next API key in rotation."""
        if not self._api_keys:
            return ""
        async with self._key_lock:
            key = self._api_keys[self._key_index]
            self._key_index = (self._key_index + 1) % len(self._api_keys)
        return key

    def _get_client_for_key(self, api_key: str) -> genai.Client:
        """Get or create a Gemini client for a specific API key."""
        if api_key not in self._clients:
            self._clients[api_key] = genai.Client(api_key=api_key)
        return self._clients[api_key]

    def _select_fallback_model(self, client: genai.Client) -> Optional[str]:
        """Pick a fallback model that supports text generation."""
        try:
            models = list(client.models.list())
        except Exception as exc:
            logger.warning(f"Gemini model listing failed: {exc}")
            return None

        def model_name(model: Any) -> str:
            name = getattr(model, "name", None) or str(model)
            return name

        def supports_generate(model: Any) -> bool:
            methods = (
                getattr(model, "supported_generation_methods", None)
                or getattr(model, "supported_methods", None)
                or []
            )
            if not methods:
                return True
            return any(m in {"generateContent", "generate_content"} for m in methods)

        candidates = [model_name(m) for m in models if supports_generate(m)]
        if not candidates:
            return None

        def allowed(name: str) -> bool:
            lowered = name.lower()
            if "deep-research" in lowered:
                return False
            if "embedding" in lowered or "embed" in lowered:
                return False
            if "vision" in lowered and "gemini" not in lowered:
                return False
            if "gemini" not in lowered:
                return False
            return True

        candidates = [c for c in candidates if allowed(c)]
        if not candidates:
            return None

        def rank(name: str) -> tuple[int, str]:
            lowered = name.lower()
            if "gemini-3" in lowered and "pro" in lowered:
                return (0, lowered)
            if "gemini-3" in lowered and "flash" in lowered:
                return (1, lowered)
            if "pro" in lowered:
                return (2, lowered)
            if "flash" in lowered:
                return (3, lowered)
            return (4, lowered)

        candidates.sort(key=rank)
        return candidates[0]
    
    def _convert_tools_to_declarations(
        self,
        tools: list[dict[str, Any]],
    ) -> list[types.Tool]:
        """
        Convert tool schemas to Gemini tool declarations.
        
        Args:
            tools: List of tool schemas with name, description, parameters
        
        Returns:
            List of Gemini Tool objects
        """
        function_declarations = []
        
        for tool in tools:
            # Convert JSON Schema to Gemini Schema format
            params = tool.get("parameters", {})
            properties = params.get("properties", {})
            required = params.get("required", [])
            
            # Build Gemini-compatible schema
            gemini_properties = {}
            for name, prop in properties.items():
                prop_type = prop.get("type", "string")
                gemini_properties[name] = types.Schema(
                    type=self._map_json_type_to_gemini(prop_type),
                    description=prop.get("description", ""),
                )
            
            schema = types.Schema(
                type=types.Type.OBJECT,
                properties=gemini_properties,
                required=required,
            )
            
            func_decl = types.FunctionDeclaration(
                name=tool["name"],
                description=tool.get("description", ""),
                parameters=schema,
            )
            function_declarations.append(func_decl)
        
        return [types.Tool(function_declarations=function_declarations)]
    
    def _map_json_type_to_gemini(self, json_type: str) -> types.Type:
        """Map JSON Schema type to Gemini Type."""
        type_map = {
            "string": types.Type.STRING,
            "number": types.Type.NUMBER,
            "integer": types.Type.INTEGER,
            "boolean": types.Type.BOOLEAN,
            "array": types.Type.ARRAY,
            "object": types.Type.OBJECT,
        }
        return type_map.get(json_type, types.Type.STRING)
    
    def _convert_messages_to_contents(
        self,
        messages: list[dict[str, Any]],
    ) -> list[types.Content]:
        """
        Convert message list to Gemini Content format.
        
        Args:
            messages: List of {"role": "user"|"assistant"|"tool", "content": ...}
        
        Returns:
            List of Gemini Content objects
        """
        contents = []
        
        for msg in messages:
            role = msg["role"]
            content = msg.get("content", "")
            
            # Map roles
            if role == "assistant":
                role = "model"
            elif role == "tool":
                role = "user"  # Tool results are sent as user messages
            
            # Handle function results
            if msg.get("tool_result"):
                # This is a function result
                func_response = types.FunctionResponse(
                    name=msg.get("tool_name", ""),
                    response=msg["tool_result"],
                )
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part(function_response=func_response)],
                ))
            else:
                contents.append(types.Content(
                    role=role,
                    parts=[types.Part(text=content)],
                ))
        
        return contents
    
    async def generate(
        self,
        system_instruction: str,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]] = None,
    ) -> GeminiResponse:
        """
        Generate a response from Gemini.
        
        Args:
            system_instruction: System prompt for the model
            messages: Conversation history
            tools: Optional list of tool schemas for function calling
        
        Returns:
            GeminiResponse with text or function call
        
        Raises:
            GeminiError: If generation fails
        """
        api_keys = self._api_keys or ([self.api_key] if self.api_key else [])
        if not api_keys:
            raise GeminiError("Gemini API key not configured", is_retryable=False)
        
        # Build configuration
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=self.config.temperature,
            max_output_tokens=self.config.max_output_tokens,
        )
        
        # Add tools if provided
        if tools:
            config.tools = self._convert_tools_to_declarations(tools)
            config.tool_config = types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode=types.FunctionCallingConfigMode.AUTO
                )
            )
        
        # Convert messages
        contents = self._convert_messages_to_contents(messages)
        
        # Execute with retry and key rotation
        last_error: Optional[Exception] = None

        for attempt in range(self.config.max_retries):
            retryable_error = False

            for _ in range(len(api_keys)):
                key = await self._next_key()
                client = self._get_client_for_key(key)
                try:
                    response = await asyncio.to_thread(
                        client.models.generate_content,
                        model=self.config.model,
                        contents=contents,
                        config=config,
                    )

                    return self._parse_response(response)

                except Exception as e:
                    last_error = e
                    error_str = str(e).lower()

                    if any(term in error_str for term in ["not found", "not supported"]):
                        fallback = self._select_fallback_model(client)
                        if fallback and fallback != self.config.model:
                            logger.warning(
                                f"Gemini model '{self.config.model}' unavailable; falling back to '{fallback}'."
                            )
                            self.config.model = fallback
                            continue

                    if any(term in error_str for term in ["rate limit", "quota", "429", "resource exhausted"]):
                        logger.warning("Gemini key hit rate limit/quota; rotating key.")
                        retryable_error = True
                        continue

                    if any(term in error_str for term in ["503", "timeout", "unavailable"]):
                        retryable_error = True
                        break

                    break

            if retryable_error and attempt < self.config.max_retries - 1:
                wait_time = self.config.retry_delay_sec * (attempt + 1)
                logger.warning(
                    f"Gemini API retryable error (attempt {attempt + 1}): {last_error}, "
                    f"retrying in {wait_time}s"
                )
                await asyncio.sleep(wait_time)
            else:
                break

        raise GeminiError(f"Gemini API failed: {last_error}", is_retryable=False)
    
    def _parse_response(self, response: Any) -> GeminiResponse:
        """Parse Gemini API response into GeminiResponse."""
        result = GeminiResponse()
        
        # Get first candidate
        if not response.candidates:
            return result
        
        candidate = response.candidates[0]
        result.finish_reason = str(candidate.finish_reason) if candidate.finish_reason else ""
        
        # Parse content parts
        if candidate.content and candidate.content.parts:
            for part in candidate.content.parts:
                # Check for function call
                if hasattr(part, 'function_call') and part.function_call:
                    fc = part.function_call
                    result.function_call = FunctionCall(
                        name=fc.name,
                        arguments=dict(fc.args) if fc.args else {},
                    )
                
                # Check for text
                if hasattr(part, 'text') and part.text:
                    result.text = part.text
        
        # Usage stats
        if hasattr(response, 'usage_metadata') and response.usage_metadata:
            result.usage = {
                "prompt_tokens": getattr(response.usage_metadata, 'prompt_token_count', 0),
                "completion_tokens": getattr(response.usage_metadata, 'candidates_token_count', 0),
                "total_tokens": getattr(response.usage_metadata, 'total_token_count', 0),
            }
        
        return result
    
    async def generate_with_function_loop(
        self,
        system_instruction: str,
        initial_message: str,
        tools: list[dict[str, Any]],
        tool_executor: Any,  # Callable[[str, dict], Awaitable[dict]]
        max_iterations: int = 10,
    ) -> list[GeminiResponse]:
        """
        Run a function calling loop until completion.
        
        Args:
            system_instruction: System prompt
            initial_message: Initial user message
            tools: Tool schemas
            tool_executor: Async function to execute tools
            max_iterations: Max function call iterations
        
        Returns:
            List of all responses
        """
        messages = [{"role": "user", "content": initial_message}]
        responses = []
        
        for _ in range(max_iterations):
            response = await self.generate(
                system_instruction=system_instruction,
                messages=messages,
                tools=tools,
            )
            responses.append(response)
            
            if response.function_call:
                # Execute the function
                result = await tool_executor(
                    response.function_call.name,
                    response.function_call.arguments,
                )
                
                # Add assistant's function call to history
                messages.append({
                    "role": "assistant",
                    "content": f"Calling {response.function_call.name}",
                })
                
                # Add function result
                messages.append({
                    "role": "tool",
                    "tool_name": response.function_call.name,
                    "tool_result": result,
                })
            else:
                # No function call, we're done
                break
        
        return responses


# Global client instance
_gemini_client: Optional[GeminiClient] = None


def get_gemini_client() -> GeminiClient:
    """Get the global Gemini client instance."""
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient()
    return _gemini_client
