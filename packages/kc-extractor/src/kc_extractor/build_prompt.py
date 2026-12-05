from pathlib import Path
from typing import Any
import json

from llm_client import build_system_prompt, build_image_content, build_text_content

SYSTEM_PROMPT = build_system_prompt(
    Path(__file__).parent / "prompts" / "kc_extraction_system.md"
)

def build_user_message(
        course_information: str,
        lecture_title: str,
        slide_content: dict[str, Any],
        slide_rendered: bytes,
        surrounding_slides: list[dict[str, Any]],
) -> dict[str, Any]:
    text = f"""
## Course

{course_information}

## Lecture

{lecture_title}

## Current Slide

{json.dumps(slide_content, ensure_ascii=False, indent=2)}

## Surrounding Slide Titles

{json.dumps(surrounding_slides, ensure_ascii=False, indent=2)}

Extract knowledge components from the current slide and its
attached rendered image.

Use retrieve_slides if additional context is necessary.
""".strip()

    return {
        "role": "user",
        "content": [
            build_text_content(text),
            build_image_content(slide_rendered),
        ]
    }

def build_messages(
    course_information: str,
    lecture_title: str,
    slide_content: dict[str, Any],
    slide_rendered: bytes,
    surrounding_slides: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        SYSTEM_PROMPT.copy(),
        build_user_message(
            course_information=course_information,
            lecture_title=lecture_title,
            slide_content=slide_content,
            slide_rendered=slide_rendered,
            surrounding_slides=surrounding_slides,
        ),
    ]

def build_tool_messages(
    tool_call_id: str,
    records: list[dict[str, Any]],
    images: list[tuple[int, bytes]],
) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = [
        {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": json.dumps(records, ensure_ascii=False),
        }
    ]

    if images:
        content = []

        for slide_n, png_bytes in images:
            content.extend([
                build_text_content(f"Rendered slide {slide_n}:"),
                build_image_content(png_bytes),
            ])

        messages.append({
            "role": "user",
            "content": content,
        })

    return messages
