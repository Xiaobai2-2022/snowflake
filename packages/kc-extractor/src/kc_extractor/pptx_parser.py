from collections.abc import Iterable, Iterator
from pathlib import Path
from pptx import Presentation
from pptx.shapes.base import BaseShape
from pptx.shapes.group import GroupShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.autoshape import Shape
import shutil
import subprocess
from tempfile import TemporaryDirectory
import pymupdf

from .error import ParserLibreOfficeError, ParserRuntimeError, RenderingValueError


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

def export_pptx_to_pdf(
        pptx_path: str | Path,
        output_dir: str | Path
) -> Path:
    source = Path(pptx_path).resolve(strict=True)
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    soffice = shutil.which("soffice")
    if soffice is None:
        raise ParserLibreOfficeError("Install LibreOffice to export PPTX files.")

    pdf_filter = (
        'pdf:impress_pdf_Export:'
        '{"ExportHiddenSlides":{"type":"boolean","value":"true"}}'
    )

    with TemporaryDirectory(dir=output_dir) as temp:
        work = Path(temp)
        result = subprocess.run(
            [
                soffice,
                f"-env:UserInstallation={(work / 'profile').as_uri()}",
                "--headless",
                "--convert-to", pdf_filter,
                "--outdir", str(work),
                str(source),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )

        exported = work / source.with_suffix(".pdf").name
        if result.returncode != 0 or not exported.is_file():
            details = result.stderr.strip() or result.stdout.strip()
            raise ParserRuntimeError(f"PDF export failed for {source.name}. {details}")

        return exported.replace(output_dir / exported.name)

def render_slides(
        pdf_path: str | Path,
        slides: Iterable[dict],
        *,
        dpi: int = 150,
) -> Iterator[tuple[dict, bytes]]:
    if dpi < 1:
        raise RenderingValueError("dpi must be positive")

    with pymupdf.open(pdf_path) as pdf:
        count = 0
        for count, record in enumerate(slides, start=1):
            if record["slide"] != count:
                raise RenderingValueError(f"Expected slide {count}, got {record['slide']}")
            if count > len(pdf):
                raise RenderingValueError(f"Slide {count} has no matching PDF page")

            page = pdf[count - 1]
            png = page.get_pixmap(dpi=dpi, alpha=False).tobytes("png")
            yield record, png

        if count != len(pdf):
            raise RenderingValueError(f"Received {count} slide records for {len(pdf)} PDF pages")
