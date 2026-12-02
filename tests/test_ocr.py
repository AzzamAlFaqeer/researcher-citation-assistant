import shutil

import pymupdf
import pytest

from rca import ocr

ocr_ready = ocr.available()


@pytest.mark.skipif(not ocr_ready, reason="tesseract binary or Python bindings not installed")
def test_ocr_reads_rendered_page():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(
        pymupdf.Rect(72, 72, 520, 300),
        "Hello world, this is an OCR test page.",
        fontsize=20,
    )
    text = ocr.pixmap_to_text(page.get_pixmap(dpi=200), lang="eng")
    doc.close()
    assert "Hello" in text
    assert "OCR" in text


def test_availability_requires_binary_and_bindings():
    if shutil.which("tesseract") is None:
        assert ocr.available() is False
    try:
        import PIL  # noqa: F401
        import pytesseract  # noqa: F401
        bindings = True
    except Exception:
        bindings = False
    if not bindings:
        assert ocr.available() is False
