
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
) -> list[dict]:
    pass