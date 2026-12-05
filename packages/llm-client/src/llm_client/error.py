class LLMError(Exception):
    """Base error for LLM client failures."""

class LLMValueError(LLMError, ValueError):
    """Invalid arguments for LLM inference."""

class LLMRequestError(LLMError):
    """HTTP request failed from the LLM server."""

class LLMInferenceError(LLMError):
    """The server returned malformed, empty, or truncated output."""

class LLMToolError(LLMError):
    """The LLM tool returned an error."""

class LLMToolValueError(LLMError, ValueError):
    """Invalid arguments for LLM Tool call."""
