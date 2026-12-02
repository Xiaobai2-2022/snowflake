from collections.abc import Iterable, Iterator
from pathlib import Path
from pptx import Presentation
from pptx.shapes.base import BaseShape
from pptx.shapes.group import GroupShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.autoshape import Shape

def shape_parser(
        shapes: Iterable[BaseShape]
) -> Iterator[dict]:
    for shape in shapes:
        if isinstance(shape, GroupShape):
            yield from shape_parser(shape.shapes)
        elif isinstance(shape, GraphicFrame) and shape.has_table:
            rows = [
                [cell.text.replace("\v", "\n") for cell in row.cells]
                for row in shape.table.rows
            ]
            yield {"type": "table", "rows": rows}
        elif isinstance(shape, Shape) and shape.text.strip():
            paragraphs = [
                {"level": p.level, "text": p.text.replace("\v", "\n")}
                for p in shape.text_frame.paragraphs
            ]
            yield {"type": "text", "paragraphs": paragraphs}
        elif not shape.has_text_frame:
            yield {"type": "visual", "name": shape.name}

def pptx_parser(
        path: str | Path,
        *,
        include_notes: bool = False
) -> Iterator[dict]:

    path = Path(path)
    deck = Presentation(str(path))

    for n, slide in enumerate(deck.slides, start=1):
        title = slide.shapes.title
        shapes = (s for s in slide.shapes if title is None or s.shape_id != title.shape_id)
        record = {
            "source": path.name,
            "slide": n,
            "title": title.text if title is not None else "",
            "shapes": list(shape_parser(shapes)),
        }
        if include_notes and slide.has_notes_slide:
            frame = slide.notes_slide.notes_text_frame
            if frame is not None and frame.text.strip():
                record["speaker_notes"] = frame.text.replace("\v", "\n")

        yield record
