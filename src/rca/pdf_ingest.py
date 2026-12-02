"""Read a PDF into per-page paragraphs, with OCR fallback for scans.

Text pages: paragraphs come from PyMuPDF's layout blocks, so the block
index doubles as the paragraph number a researcher can cite.
Scanned pages (no text blocks): rendered at 200 dpi and sent to Tesseract
when OCR is allowed and available.
"""

from pathlib import Path

import pymupdf

from . import ocr
from .chunking import normalize, split_paragraphs
from .errors import (
    EncryptedPDFError,
    NoTextNoOCRError,
    UnreadableFileError,
    UnsupportedFileTypeError,
)
from .types import PageText


def _paragraphs_from_page(page):
    paragraphs = []
    for block in page.get_text("blocks"):
        if block[6] != 0:  # 0 = text block, 1 = image block
            continue
        text = normalize(block[4])
        if text:
            paragraphs.append(text)
    return paragraphs


def _detect_ocr_language(doc, samples=5):
    """Pick the OCR language from pages spread through the whole book.

    Only pages without embedded text count. A cover in another script must
    not decide the language of the whole book.
    """
    total = len(doc)
    idx = sorted({round(i * (total - 1) / max(samples - 1, 1)) for i in range(min(samples, total))})
    pixes = [doc[i].get_pixmap(dpi=150) for i in idx if not doc[i].get_text("text").strip()]
    if not pixes:
        return None
    return ocr.pick_language_multi(pixes)


def extract_pages(path, allow_ocr=True, ocr_lang="auto", progress=None):
    """Return (pages, metadata) for a PDF, or raise a polite RCAError.

    progress(done, total), if given, is called after every page."""
    pdf_path = Path(path)
    if pdf_path.suffix.lower() != ".pdf":
        raise UnsupportedFileTypeError(pdf_path.name)
    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:
        raise UnreadableFileError(pdf_path.name) from exc
    with doc:
        if doc.needs_pass:
            raise EncryptedPDFError(pdf_path.name)
        metadata = dict(doc.metadata or {})
        pages = []
        chosen_lang = None
        total = len(doc)
        if progress:
            progress(0, total)
        for i, page in enumerate(doc):
            paragraphs = _paragraphs_from_page(page)
            method = "text"
            if not paragraphs and allow_ocr and ocr.available():
                pix = page.get_pixmap(dpi=200)
                if ocr_lang == "auto" and chosen_lang is None:
                    chosen_lang = _detect_ocr_language(doc) or "eng"
                text = ocr.pixmap_to_text(
                    pix, lang=chosen_lang if ocr_lang == "auto" else ocr_lang)
                paragraphs = split_paragraphs(text)
                if paragraphs:
                    method = "ocr"
            pages.append(PageText(pdf_path.name, i + 1, paragraphs, method))
            if progress:
                progress(i + 1, total)
    if not any(pg.paragraphs for pg in pages):
        raise NoTextNoOCRError(pdf_path.name, len(pages), ocr.available(), allow_ocr)
    return pages, metadata
