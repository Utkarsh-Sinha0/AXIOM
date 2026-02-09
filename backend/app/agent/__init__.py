# Agent Module - Gemini Orchestration
"""
AXIOM Urban V2.0 - Agent Module
AI-powered analysis orchestration using Gemini 2.0 function calling.
"""

from app.agent.stages import Stage, can_transition, STAGE_TRANSITIONS
from app.agent.gemini_client import GeminiClient, GeminiResponse, FunctionCall, get_gemini_client
from app.agent.tool_schemas import (
    TOOL_SCHEMAS,
    get_tool_schema,
    get_all_tool_schemas,
    validate_tool_input,
)
from app.agent.tool_router import ToolRouter, ToolResult
from app.agent.thought_logger import ThoughtLogger
__all__ = [
    # Stages
    "Stage",
    "can_transition",
    "STAGE_TRANSITIONS",
    # Gemini
    "GeminiClient",
    "GeminiResponse",
    "FunctionCall",
    "get_gemini_client",
    # Tools
    "TOOL_SCHEMAS",
    "get_tool_schema",
    "get_all_tool_schemas",
    "validate_tool_input",
    "ToolRouter",
    "ToolResult",
    # Logging
    "ThoughtLogger",
    # Orchestrator
    "Orchestrator",
    "run_analysis",
]


def __getattr__(name: str):
    if name in {"Orchestrator", "run_analysis"}:
        from app.agent.orchestrator import Orchestrator, run_analysis

        return {"Orchestrator": Orchestrator, "run_analysis": run_analysis}[name]
    raise AttributeError(f"module 'app.agent' has no attribute '{name}'")
