from collections.abc import Sequence
from typing import Any

from llm_client import LLMToolValueError
from kc_extractor import ExtractorValueError

RETRIEVE_SLIDES_TOOL = {
    "type": "function",
    "function": {
        "name": "retrieve_slides",
        "description": (
            "Retrieve surrounding slides from the same lecture. "
            "Negative offsets retrieve previous slides. "
            "Positive offsets retrieve subsequent slides."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "offsets": {
                    "type": "array",
                    "items": {
                        "type": "integer",
                        "minimum": -10,
                        "maximum": 10
                    },
                    "minItems": 1,
                    "maxItems": 10,
                    "uniqueItems": True,
                    "description": "Relative slide offsets, excluding zero."
                },
                "include_images": {
                    "type": "boolean",
                    "description": "Include rendered slide images.",
                    "default": False
                }
            },
            "required": ["offsets"],
            "additionalProperties": False
        }
    }
}

def retrieve_slides(
        offsets: list[int],
        include_images: bool = False,
        *,
        current_slide_n: int,
        rendered_slides: Sequence[tuple[dict[str, Any], bytes]]
) -> tuple[list[dict[str, Any]], list[tuple[int, bytes]]]:
    if type(current_slide_n) is not int or not 1 <= current_slide_n <= len(rendered_slides):
        raise ExtractorValueError("Invalid slide number.")
    if not isinstance(offsets, list) or not 1 <= len(offsets) <= 10:
        raise LLMToolValueError("Must provide between 1 and 10 offsets.")
    if any(type(n) is not int or not 1 <= abs(n) <= 10 for n in offsets):
        raise LLMToolValueError("Offsets must be between -10 and 10.")
    if len(set(offsets)) != len(offsets):
        raise LLMToolValueError("Offsets must be unique.")
    if not isinstance(include_images, bool):
        raise LLMToolValueError("Variable include_images must be boolean.")

    records: list[dict[str, Any]] = []
    images: list[tuple[int, bytes]] = []

    for offset in offsets:
        n = current_slide_n + offset

        if not 1 <= n <= len(rendered_slides):
            raise LLMToolValueError(f"Slide number {n} out of lecture.")

        record, png_bytes = rendered_slides[n - 1]

        if record['slide'] != n:
            raise ExtractorValueError(f"Requested slide {n}, got {record['slide']}")

        records.append({
            **record,
            "offset": offset,
        })

        if include_images:
            images.append((n, png_bytes))

    return records, images
