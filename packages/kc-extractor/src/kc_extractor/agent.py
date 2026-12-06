import json
from collections.abc import Sequence
from time import perf_counter
from typing import Any

from console import (
    log_success,
    log_info,
    log_warning,
    log_fail,
)
from llm_client import (
    LLMResponse,
    LLMError,
    LLMValueError,
)
from shared import SnowflakeAgent
from kc_extractor.models import (
    KCExtractionInput,
    KCExtractionOutput,
    KnowledgeComponent,
    KnowledgeTypes,
    InstructionalRoles,
    InstructionalImportance,
)
from kc_extractor.build_prompt import (
    build_messages,
    build_tool_messages,
)
from kc_extractor.error import (
    ExtractorRuntimeError,
    ExtractorValueError,
)
from kc_extractor.tools.retrieve_slides import (
    RETRIEVE_SLIDES_TOOL,
    retrieve_slides,
)

class KCExtractorAgent(
    SnowflakeAgent[KCExtractionInput, KCExtractionOutput]
):
    _tools = [
        RETRIEVE_SLIDES_TOOL,
    ]

    @staticmethod
    def _build_messages(
            task: KCExtractionInput,
    ) -> list[dict[str, Any]]:
        slides = task.rendered_slides
        index = task.current_slide_n - 1
        window = task.window
        slide_content, slide_rendered = task.current_slide

        surrounding_slides = [
            {
                "slide": i + 1,
                "offset": i - index,
                "title": slides[i][0].get("title", ""),
            }
            for i in range(
                max(0, index - window),
                min(len(slides), index + window + 1),
            )
            if i != index
        ]

        return build_messages(
            course_information=task.course_information,
            lecture_title=task.lecture_title,
            slide_content=slide_content,
            slide_rendered=slide_rendered,
            surrounding_slides=surrounding_slides,
        )

    @staticmethod
    def _build_assistant_message(
            response: LLMResponse,
    ) -> dict[str, Any]:
        message: dict[str, Any] = {
            "role": "assistant",
            "content": response.content or "",
        }

        if response.tool_calls:
            message["tool_calls"] = response.tool_calls

        return message

    @staticmethod
    def _build_tool_error_message(
            tool_call_id: str,
            error: str,
    ) -> dict[str, Any]:
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": json.dumps(
                {"error": error},
                ensure_ascii=False,
            ),
        }

    @staticmethod
    def _parse_tool_arguments(
            arguments: str | dict[str, Any],
    ) -> dict[str, Any]:
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)

            except json.JSONDecodeError as exc:
                raise ExtractorValueError(
                    f"Invalid tool argument JSON: {exc}"
                ) from exc

        if not isinstance(arguments, dict):
            raise ExtractorValueError(
                "Tool arguments must be a JSON object."
            )

        return arguments

    def _handle_tool_calls(
            self,
            tool_calls: Sequence[dict[str, Any]],
            task: KCExtractionInput,
    ) -> tuple[list[dict[str, Any]], set[int]]:
        messages: list[dict[str, Any]] = []
        retrieved_slides: set[int] = set()

        for tool_call in tool_calls:
            try:
                tool_call_id = tool_call["id"]

                if not isinstance(tool_call_id, str) or not tool_call_id:
                    raise ValueError("Invalid tool call ID.")

            except (KeyError, TypeError, ValueError) as exc:
                raise ExtractorRuntimeError(
                    f"Malformed tool call: {tool_call}"
                ) from exc

            log_info(f"Tool call ID: {tool_call_id}")

            try:
                function = tool_call["function"]
                name = function["name"]

                arguments = self._parse_tool_arguments(
                    function["arguments"]
                )

                log_info(f"Tool requested: {name}")
                log_info(f"Tool arguments: {arguments}")

                if name != "retrieve_slides":
                    raise ExtractorValueError(
                        f"Unknown tool: {name}"
                    )

                unexpected = arguments.keys() - {
                    "offsets",
                    "include_images",
                }

                if unexpected:
                    raise ExtractorValueError(
                        f"Unexpected tool arguments: {sorted(unexpected)}"
                    )

                offsets = arguments["offsets"]
                include_images = arguments.get(
                    "include_images", False
                )

                records, images = retrieve_slides(
                    offsets=offsets,
                    include_images=include_images,
                    current_slide_n=task.current_slide_n,
                    rendered_slides=task.rendered_slides,
                )

            except (
                KeyError,
                TypeError,
                ValueError,
                ExtractorValueError,
            ) as exc:
                log_warning(f"Tool execution failed: {exc}")

                messages.append(
                    self._build_tool_error_message(
                        tool_call_id=tool_call_id,
                        error=str(exc),
                    )
                )

                continue

            tool_messages = build_tool_messages(
                tool_call_id=tool_call_id,
                records=records,
                images=images,
            )

            slide_numbers = {
                record["slide"]
                for record in records
            }

            messages.extend(tool_messages)
            retrieved_slides.update(slide_numbers)

            log_success(
                f"Retrieved slides: {sorted(slide_numbers)}"
            )

        tool_responses = [
            message
            for message in messages
            if message["role"] == "tool"
        ]

        supplementary_messages = [
            message
            for message in messages
            if message["role"] != "tool"
        ]

        return (
            tool_responses + supplementary_messages,
            retrieved_slides,
        )

    @staticmethod
    def _parse_knowledge_component(
            record: dict[str, Any],
            task: KCExtractionInput,
    ) -> KnowledgeComponent:
        for field in ("name", "description", "evidence"):
            value = record[field]

            if not isinstance(value, str) or not value.strip():
                raise ExtractorValueError(
                    f"'{field}' must be a non-empty string."
                )

        prerequisites = record.get("prerequisites", [])

        if not isinstance(prerequisites, list) or not all(
                isinstance(p, str) and p.strip()
                for p in prerequisites
        ):
            raise ExtractorValueError(
                "'prerequisites' must be a list of non-empty strings."
            )

        context_slides = record.get("context_slides", [])

        if not isinstance(context_slides, list) or not all(
                type(n) is int
                and 1 <= n <= len(task.rendered_slides)
                for n in context_slides
        ):
            raise ExtractorValueError(
                "'context_slides' contains invalid slide numbers."
            )

        return KnowledgeComponent(
            slide_id=(
                task.lecture_title,
                task.current_slide_n,
            ),
            name=record["name"],
            description=record["description"],
            knowledge_type=KnowledgeTypes(
                record["knowledge_type"]
            ),
            instructional_role=InstructionalRoles(
                record["instructional_role"]
            ),
            instructional_importance=InstructionalImportance(
                record["instructional_importance"]
            ),
            evidence=record["evidence"],
            prerequisites=tuple(prerequisites),
            context_slides=tuple(context_slides),
        )

    def _parse_knowledge_components(
            self,
            response: LLMResponse,
            task: KCExtractionInput,
    ) -> tuple[KnowledgeComponent, ...]:
        try:
            data = response.parse_json()

        except ValueError as exc:
            raise ExtractorRuntimeError(
                f"Failed to decode KC extraction response: {exc}"
            ) from exc

        raw_kcs = data.get("knowledge_components")

        if not isinstance(raw_kcs, list):
            raise ExtractorRuntimeError(
                "'knowledge_components' must be a list."
            )

        kcs: list[KnowledgeComponent] = []

        for i, record in enumerate(raw_kcs, start=1):
            if not isinstance(record, dict):
                raise ExtractorRuntimeError(
                    f"Knowledge component {i} must be a JSON object."
                )

            try:
                kc = self._parse_knowledge_component(
                    record=record,
                    task=task,
                )

            except (
                    LLMValueError,
                    ExtractorValueError,
            ) as exc:
                raise ExtractorRuntimeError(
                    f"Invalid knowledge component {i}: {exc}"
                ) from exc

            kcs.append(kc)

        return tuple(kcs)

    def _resolve_max_tool_rounds(
            self,
            task: KCExtractionInput,
    ) -> int:
        max_tool_rounds = (
            task.max_tool_rounds
            if task.max_tool_rounds is not None
            else self._max_tool_rounds
        )

        if max_tool_rounds is None:
            return 0

        if type(max_tool_rounds) is not int or max_tool_rounds < 0:
            raise ExtractorValueError(
                "Maximum tool rounds must be a non-negative integer."
            )

        return max_tool_rounds

    def run(
            self,
            task: KCExtractionInput,
    ) -> KCExtractionOutput:
        start = perf_counter()

        log_info(
            f"Running KC extraction for {task.lecture_title}, "
            f"slide {task.current_slide_n}."
        )

        max_tool_rounds = self._resolve_max_tool_rounds(task)

        log_info(f"Maximum tool rounds: {max_tool_rounds}")
        log_info(f"Context window: {task.window}")

        log_info("Building KC extraction messages...")

        try:
            messages = self._build_messages(task)

        except (ExtractorRuntimeError, ExtractorValueError) as exc:
            log_fail(
                f"Failed to build KC extraction messages: {exc}"
            )
            raise

        log_success("KC extraction messages built successfully.")

        responses: list[LLMResponse] = []
        retrieved_slides: set[int] = set()

        for i in range(max_tool_rounds + 1):
            enable_tools = i < max_tool_rounds

            log_info(
                f"Inference round {i + 1}, "
                f"tool rounds used {i}, "
                f"tools enabled {enable_tools}."
            )

            log_info(
                f"Running LLM model: {self._model or 'Unknown'}"
            )

            try:
                response = self._execute(
                    messages=messages,
                    temperature=self._temperature,
                    enable_tools=enable_tools,
                )

            except LLMError as exc:
                log_fail(
                    f"Inference round {i + 1} failed: {exc}"
                )
                raise

            responses.append(response)

            log_success(
                f"Inference round {i + 1} finished."
            )

            if response.finish_reason == "length":
                raise ExtractorRuntimeError(
                    "LLM response was truncated."
                )

            if not response.tool_calls:
                break

            if not enable_tools:
                raise ExtractorRuntimeError(
                    "Model requested tools after reaching "
                    "the maximum number of tool rounds."
                )

            log_info(
                f"Processing {len(response.tool_calls)} tool calls."
            )

            messages.append(
                self._build_assistant_message(response)
            )

            try:
                tool_messages, slide_numbers = (
                    self._handle_tool_calls(
                        tool_calls=response.tool_calls,
                        task=task,
                    )
                )

            except (ExtractorRuntimeError, ExtractorValueError) as exc:
                log_fail(f"Tool handling failed: {exc}")
                raise

            messages.extend(tool_messages)
            retrieved_slides.update(slide_numbers)

        final_response = responses[-1]

        log_info("Parsing extracted knowledge components...")

        try:
            kcs = self._parse_knowledge_components(
                response=final_response,
                task=task,
            )

        except ExtractorRuntimeError as exc:
            log_fail(f"Failed to parse knowledge components: {exc}")
            raise

        time_elapsed = perf_counter() - start

        log_success(
            f"Extracted {len(kcs)} knowledge components."
        )

        log_info(f"Retrieved slides: {sorted(retrieved_slides)}")
        log_info(f"Inference rounds: {len(responses)}")
        log_info(f"Tool rounds: {len(responses) - 1}")
        log_info(f"Time elapsed: {time_elapsed:.2f}s")

        log_success(
            f"KC extraction completed for "
            f"{task.lecture_title}, slide {task.current_slide_n}."
        )

        return KCExtractionOutput(
            lecture_title=task.lecture_title,
            current_slide_n=task.current_slide_n,
            n_slides=len(task.rendered_slides),
            kcs=kcs,
            retrieved_slides=tuple(sorted(retrieved_slides)),
            responses=tuple(responses),
            time_elapsed=time_elapsed,
        )
