import time
from dataclasses import dataclass, field
from typing import Any
import requests
import json
import re

from console import log_fail, log_info, log_success
from .error import LLMInferenceError, LLMRequestError, LLMValueError

@dataclass(frozen=True)
class LLMResponse:
    content: str
    reasoning: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    finish_reason: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    elapsed_seconds: float = 0.0

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)

    def to_message(self) -> dict[str, Any]:
        message: dict[str, Any] = {
            "role": "assistant",
            "content": self.content,
        }
        if self.tool_calls:
            message["tool_calls"] = self.tool_calls
        return message

    def parse_json(self) -> dict[str, Any]:
        content = (self.content or "").strip()

        if not content:
            raise LLMValueError("LLM returned empty content.")

        match = re.fullmatch(
            r"```(?:json)?\s*(.*?)\s*```",
            content,
            flags=re.DOTALL | re.IGNORECASE,
        )

        if match:
            content = match.group(1).strip()

        data = json.loads(content)

        if not isinstance(data, dict):
            raise LLMValueError("Expected a JSON object.")

        return data

def run_llm(
        messages: list[dict[str, Any]],
        model: str,
        base_url: str,
        temperature: float = 0.1,
        max_tokens: int | None = None,
        connect_timeout: float = 10,
        inference_timeout: float = 14400,
        reasoning_effort: str | None = None,
        tools: list[dict[str, Any]] | None = None,
) -> LLMResponse:
    if not messages:
        raise LLMValueError("At least one message is required.")
    if max_tokens is not None and max_tokens < 1:
        raise LLMValueError("max_tokens must be at least 1.")
    if connect_timeout <= 0 or inference_timeout <= 0:
        raise LLMValueError("Both timeouts must be greater than zero.")

    api_base = base_url.rstrip("/")
    if not api_base.endswith("/v1"):
        api_base += "/v1"
    endpoint = f"{api_base}/chat/completions"

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens

    if tools is not None:
        payload["tools"] = tools

    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort

    log_info(f"Sending request to {endpoint}")
    log_info(
        f"Model={model}, messages={len(messages)}, temperature={temperature}, "
        f"max_tokens={max_tokens if max_tokens is not None else 'default'}"
    )

    start_time = time.perf_counter()
    try:
        with requests.post(
            endpoint,
            json=payload,
            timeout=(connect_timeout, inference_timeout),
        ) as response:
            elapsed = time.perf_counter() - start_time
            log_info(f"Received HTTP {response.status_code} in {elapsed:.2f}s")
            response.raise_for_status()
            data = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        detail = "Could not decode the server's chat completion response."
        log_fail(detail)
        raise LLMInferenceError(detail) from exc

    except requests.RequestException as exc:
        detail = f"LLM request to {endpoint} failed: {exc}"
        if exc.response is not None and exc.response.text:
            detail += f"\n{exc.response.text[:500]}"
        log_fail(detail)
        raise LLMRequestError(detail) from exc

    try:
        if not isinstance(data, dict):
            raise LLMInferenceError("Expected a chat completion object.")

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMInferenceError("LLM response contains no choices.")

        choice = choices[0]
        if not isinstance(choice, dict):
            raise LLMInferenceError("Expected the first choice to be an object.")

        if choice.get("finish_reason") == "length":
            raise LLMInferenceError("LLM output reached the token limit.")

        message = choice.get("message")
        if not isinstance(message, dict):
            raise LLMInferenceError("LLM response is missing the assistant message.")

        content = message.get("content")
        if content is None:
            content = ""

        if not isinstance(content, str):
            raise LLMInferenceError("Expected text content or null.")

        tool_calls = message.get("tool_calls")

        if tool_calls is None:
            tool_calls = []

        if not isinstance(tool_calls, list):
            raise LLMInferenceError("Expected tool_calls to be a list.")

        for call in tool_calls:
            if not isinstance(call, dict):
                raise LLMInferenceError("Invalid tool call.")

            function = call.get("function")

            if (
                    call.get("type") != "function"
                    or not isinstance(call.get("id"), str)
                    or not isinstance(function, dict)
                    or not isinstance(function.get("name"), str)
                    or not isinstance(function.get("arguments"), str)
            ):
                raise LLMInferenceError("Malformed function tool call.")

        if not content.strip() and not tool_calls:
            raise LLMInferenceError("LLM returned neither text nor tool calls.")

    except LLMInferenceError as exc:
        log_fail(f"LLM inference failed: {exc}")
        raise

    reasoning = message.get("reasoning") or message.get("reasoning_content")
    if not isinstance(reasoning, str) or not reasoning.strip():
        reasoning = None

    usage = data.get("usage")
    if isinstance(usage, dict):
        log_info(
            f"Token usage: prompt={usage.get('prompt_tokens', 'N/A')}, "
            f"completion={usage.get('completion_tokens', 'N/A')}, "
            f"total={usage.get('total_tokens', 'N/A')}"
        )

    log_success(
        f"LLM response received, length={len(content)} chars, tool_calls={len(tool_calls)}"
    )

    for call in tool_calls:
        log_info(f"Tool requested: {call['function']['name']}")

    return LLMResponse(
        content=content,
        reasoning=reasoning,
        tool_calls=tool_calls,
        finish_reason=choice.get("finish_reason"),
        usage=usage if isinstance(usage, dict) else {},
        elapsed_seconds=elapsed,
    )
