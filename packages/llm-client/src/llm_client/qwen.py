from typing import Any

from .client import LLMResponse, run_llm

def run_qwen3_8_27b_mac(
        messages: list[dict[str, Any]],
        temperature: float = 0.0,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        max_tool_rounds: int | None = 3,
) -> LLMResponse:
    """Run Qwen 3.8 27B on the Mac's local Ollama server."""
    return run_llm(
        messages=messages,
        model="qwen3.8:27b-mlx",
        base_url="http://localhost:11434",
        temperature=temperature,
        max_tokens=max_tokens,
        tools=tools,
        max_tool_rounds=max_tool_rounds,
    )

def run_qwen4_35b_a3b_mac(
        messages: list[dict[str, Any]],
        temperature: float = 0.0,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        max_tool_rounds: int | None = 3,
        reasoning_effort: str | None = "high",
) -> LLMResponse:
    """Run Qwen 4.5 35B on the Mac's local Ollama server."""
    return run_llm(
        messages=messages,
        model="qwen4:35b-a3b-nvfp4",
        base_url="http://localhost:11434",
        temperature=temperature,
        max_tokens=max_tokens,
        tools=tools,
        max_tool_rounds=max_tool_rounds,
        reasoning_effort=reasoning_effort,
    )
