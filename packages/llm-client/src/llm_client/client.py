import time
from dataclasses import dataclass
from typing import Any
import requests

from console import log_fail, log_info, log_success
from .error import LLMInferenceError, LLMRequestError, LLMValueError

@dataclass(frozen=True)
class LLMResponse:
    content: str
    reasoning: str | None = None

def run_llm(
    messages: list[dict[str, Any]],
    model: str,
    base_url: str,
    temperature: float = 0.1,
    max_tokens: int | None = None,
    connect_timeout: float = 10,
    inference_timeout: float = 14400,
) -> LLMResponse:
    """Return the generated text and any separately supplied reasoning.

    Both timeouts are in seconds. The inference timeout controls how long
    the client waits between reads from the server.

    Raises:
        LLMValueError: A request argument is invalid.
        LLMRequestError: The request failed, timed out, or returned an HTTP error.
        LLMInferenceError: The response was malformed, empty, or truncated.
    """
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
        if not isinstance(content, str) or not content.strip():
            raise LLMInferenceError("LLM returned no text content.")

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

    log_success(f"LLM response received, length={len(content)} chars")
    return LLMResponse(content=content, reasoning=reasoning)
