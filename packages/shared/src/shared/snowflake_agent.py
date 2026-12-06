from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, Generic, TypeVar, ClassVar

from llm_client import LLMResponse

InputType = TypeVar("InputType")
OutputType = TypeVar("OutputType")

class SnowflakeAgent(
    ABC,
    Generic[InputType, OutputType]
):

    _tools: ClassVar[list[dict[str, Any]] | None] = None

    def __init__(
            self,
            run_llm: Callable[..., LLMResponse],
            *,
            temperature: float = 0.0,
            max_tool_rounds: int | None = None,
            model: str | None = None,
    ) -> None:
        self._run_llm = run_llm
        self._temperature = temperature
        self._max_tool_rounds = max_tool_rounds
        self._model = model

    def _execute(
            self,
            messages: list[dict[str, Any]],
            *,
            temperature: float | None = None,
            enable_tools: bool = True,
            **kwargs: Any,
    ) -> LLMResponse:
        if temperature is None:
            temperature = self._temperature

        return self._run_llm(
            messages=messages,
            temperature=temperature,
            tools=self._tools if enable_tools else None,
            **kwargs,
        )

    @abstractmethod
    def run(
            self,
            task: InputType,
    ) -> OutputType:
        ...
