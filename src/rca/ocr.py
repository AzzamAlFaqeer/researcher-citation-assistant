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


def _image(pix):
    import io

    from PIL import Image

    return Image.open(io.BytesIO(pix.tobytes("png")))


def _score(img, lang):
    """Mean word confidence of one OCR pass, 0 when nothing was read."""
    import pytesseract

    try:
        data = pytesseract.image_to_data(
            img, lang=lang, output_type=pytesseract.Output.DICT)
    except Exception:
        return 0.0
    confs = [float(c) for c, t in zip(data["conf"], data["text"])
             if t.strip() and float(c) >= 0]
    if not confs:
        return 0.0
    # reward both confidence and amount of text read
    return (sum(confs) / len(confs)) * min(1.0, len(confs) / 30)


def pick_language(pix):
    """Choose the installed OCR language that reads this page best.

    Forcing "ara+eng" on an English page makes the Arabic model win and
    return garbage (found in the round-3 scan benchmark), so the language is
    chosen per document by scoring each installed candidate on its first
    scanned page. Falls back to Tesseract's default when nothing is
    installed beyond it.
    """
    import pytesseract

    try:
        installed = [l for l in pytesseract.get_languages() if l != "osd"]
    except Exception:
        return None
    if len(installed) <= 1:
        return installed[0] if installed else None
    img = _image(pix)
    scored = [(_score(img, lang), lang) for lang in installed[:4]]
    best = max(scored)
    return best[1] if best[0] > 0 else installed[0]


def pick_language_multi(pixes):
    """Choose one OCR language for a whole document from several pages.

    Judging by the first page alone fails on real books: a Latin-script
    cover or title page made a 421-page Arabic book be read as English.
    Scores add up over pages spread through the book.
    """
    import pytesseract

    try:
        installed = [l for l in pytesseract.get_languages() if l != "osd"]
    except Exception:
        return None
    if len(installed) <= 1:
        return installed[0] if installed else None
    imgs = [_image(p) for p in pixes]
    scored = [(sum(_score(img, lang) for img in imgs), lang) for lang in installed[:4]]
    best = max(scored)
    return best[1] if best[0] > 0 else installed[0]


def pixmap_to_text(pix, lang="auto"):
    """OCR one rendered PDF page (a fitz.Pixmap). Returns '' on failure.

    Falls back to Tesseract's default language if the requested language
    data (e.g. Arabic) is not installed.
    """
    import pytesseract

    img = _image(pix)
    if lang == "auto":
        lang = pick_language(pix)
    for attempt in (lang, None):
        try:
            kwargs = {"lang": attempt} if attempt else {}
            return pytesseract.image_to_string(img, **kwargs)
        except Exception:
            continue
    return ""
