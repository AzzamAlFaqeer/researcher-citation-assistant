"""Thin wrapper around Tesseract OCR, imported lazily.

Used only for scanned pages (no embedded text). If the tesseract binary
or the Python bindings are missing, `available()` is False and the caller
turns that into a polite NoTextNoOCRError with install suggestions.
"""

import shutil


def available():
    """True only if the tesseract binary AND the Python bindings exist."""
    if shutil.which("tesseract") is None:
        return False
    try:
        import PIL  # noqa: F401
        import pytesseract  # noqa: F401
    except Exception:
        return False
    return True


def pixmap_to_text(pix, lang="ara+eng"):
    """OCR one rendered PDF page (a fitz.Pixmap). Returns '' on failure.

    Falls back to Tesseract's default language if the requested language
    data (e.g. Arabic) is not installed.
    """
    import io

    from PIL import Image
    import pytesseract

    img = Image.open(io.BytesIO(pix.tobytes("png")))
    for attempt in (lang, None):
        try:
            kwargs = {"lang": attempt} if attempt else {}
            return pytesseract.image_to_string(img, **kwargs)
        except Exception:
            continue
    return ""
