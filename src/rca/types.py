"""Shared data types for the citation assistant."""

from dataclasses import dataclass


@dataclass
class PageText:
    """Extracted text of one PDF page, as normalized paragraphs."""

    file: str          # original file name (for citations)
    page: int          # 1-based page number
    paragraphs: list   # list[str], whitespace-normalized, in reading order
    method: str = "text"  # "text" (embedded) or "ocr" (scanned page)


@dataclass
class Chunk:
    """A searchable passage: one or more consecutive paragraphs of one page."""

    text: str
    file: str
    page: int           # 1-based page number
    para_start: int     # 0-based index of first paragraph on the page
    para_end: int       # 0-based index of last paragraph on the page
    chunk_id: int = 0
    method: str = "text"
