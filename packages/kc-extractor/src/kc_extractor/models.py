from dataclasses import dataclass, replace
from typing import Any, Self
from collections.abc import Sequence
from enum import StrEnum

from llm_client import LLMResponse
from .error import ExtractorValueError

class KnowledgeTypes(StrEnum):
    CONCEPTUAL = "conceptual"
    PROCEDURAL = "procedural"
    SYNTACTIC = "syntactic"
    SEMANTIC = "semantic"
    STRATEGIC = "strategic"

class InstructionalRoles(StrEnum):
    INTRODUCED = "introduced"
    EXPLAINED = "explained"
    DEMONSTRATED = "demonstrated"
    REINFORCED = "reinforced"
    UNKNOWN = "unknown"

class InstructionalImportance(StrEnum):
    PRIMARY = "primary"
    SUPPORTING = "supporting"

@dataclass(frozen=True, slots=True)
class KnowledgeComponent:
    slide_id: tuple[str, int]
    name: str
    description: str
    knowledge_type: KnowledgeTypes
    instructional_role: InstructionalRoles
    instructional_importance: InstructionalImportance
    evidence: str
    prerequisites: tuple[str, ...] = ()
    context_slides: tuple[int, ...] = ()

@dataclass(frozen=True)
class KCExtractionInput:
    course_information: str
    lecture_title: str
    rendered_slides: Sequence[tuple[dict[str, Any], bytes]]
    current_slide_n: int
    window: int = 5
    max_tool_rounds: int | None = 3

    def __post_init__(
            self
    ) -> None:
        if not 1 <= self.current_slide_n <= len(self.rendered_slides):
            raise ExtractorValueError("Current slide is out of range.")
        if self.window < 0:
            raise ExtractorValueError("Window must be positive.")

    @property
    def current_slide(
            self
    ) -> tuple[dict[str, Any], bytes]:
        return self.rendered_slides[self.current_slide_n - 1]

    def next_input(
            self
    ) -> Self | None:
        if self.current_slide_n >= len(self.rendered_slides):
            return None
        return replace(self, current_slide_n=self.current_slide_n + 1)

@dataclass(frozen=True, slots=True)
class KCExtractionOutput:
    lecture_title: str
    current_slide_n: int
    n_slides: int
    kcs: tuple[KnowledgeComponent, ...]
    retrieved_slides: tuple[int, ...]
    responses: tuple[LLMResponse, ...]
    time_elapsed: float

    @property
    def inference_rounds(self) -> int:
        return len(self.responses)

    @property
    def tool_rounds(self) -> int:
        return sum(
            bool(response.tool_calls)
            for response in self.responses
        )

    @property
    def final_response(self) -> LLMResponse:
        return self.responses[-1]
