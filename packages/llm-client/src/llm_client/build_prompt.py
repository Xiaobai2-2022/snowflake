import base64
from pathlib import Path
from typing import Any

from llm_client import LLMValueError

def build_system_prompt(
        path: str | Path
) -> dict[str, str]:
    content = Path(path).read_text(encoding="utf-8").strip()

    if not content:
        raise LLMValueError(f"System prompt is empty: {path}")

    return {
        "role": "system",
        "content": content,
    }

def build_text_content(text: str) -> dict[str, str]:
    return {
        "type": "text",
        "text": text,
    }

def build_image_content(
    image: bytes,
    mime_type: str = "image/png",
) -> dict[str, Any]:
    image_b64 = base64.b64encode(image).decode("ascii")

    return {
        "type": "image_url",
        "image_url": {
            "url": f"data:{mime_type};base64,{image_b64}",
        },
    }
