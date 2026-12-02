"""Researcher Citation Assistant (RCA).

Upload a book or paper (PDF, Arabic/English, text or scanned), ask a
research question, and get verbatim quotes with file, page and paragraph,
an APA-style reference, and a clearly marked machine explanation.
"""

__version__ = "0.1.0"

from .errors import (  # noqa: F401
    EmptyQueryError,
    EncryptedPDFError,
    NoRelevantPassagesError,
    NoTextNoOCRError,
    RCAError,
    UnreadableFileError,
    UnsupportedFileTypeError,
)
from .pipeline import Answer, Assistant, IngestReport, Quote  # noqa: F401

__all__ = [
    "Answer",
    "Assistant",
    "EmptyQueryError",
    "EncryptedPDFError",
    "IngestReport",
    "NoRelevantPassagesError",
    "NoTextNoOCRError",
    "Quote",
    "RCAError",
    "UnreadableFileError",
    "UnsupportedFileTypeError",
    "__version__",
]
