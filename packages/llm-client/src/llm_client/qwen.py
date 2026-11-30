from typing import Any

from .client import LLMResponse, run_llm

def run_qwen3_8_mac(
    messages: list[dict[str, Any]],
    temperature: float = 0.0,
    max_tokens: int | None = None,
) -> LLMResponse:
    """Run Qwen 3.8 27B on the Mac's local Ollama server."""
    return run_llm(
        messages=messages,
        model="qwen3.8:27b-mlx",
        base_url="http://localhost:11434",
        temperature=temperature,
        max_tokens=max_tokens,
    )
