class ExtractorError(Exception):
    """Base error for Extractor failures."""

class ExtractorValueError(ExtractorError, ValueError):
    """Value error for Extractor failures."""

class ParserError(ExtractorError):
    """Base error for pptx Parser failures."""

class ParserLibreOfficeError(ParserError, FileNotFoundError):
    """Libre Office for pptx Parser does not exist."""

class ParserRuntimeError(ParserError, RuntimeError):
    """Runtime error for pptx Parser failures."""

class RenderingError(ExtractorError):
    """Base error for Image Render failures."""

class RenderingValueError(RenderingError, ValueError):
    """Value error for Image Render failures."""

class ExtractorRuntimeError(ExtractorError, RuntimeError):
    """Runtime error for KC Extractor failures."""
