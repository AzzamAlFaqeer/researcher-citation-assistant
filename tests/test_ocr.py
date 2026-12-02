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


@pytest.mark.skipif(not ocr_ready, reason="tesseract binary or Python bindings not installed")
def test_pick_language_chooses_english_for_english_page():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(
        pymupdf.Rect(72, 72, 520, 300),
        "The quick brown fox jumps over the lazy dog near the river bank.",
        fontsize=20,
    )
    picked = ocr.pick_language(page.get_pixmap(dpi=200))
    doc.close()
    langs = []
    try:
        import pytesseract
        langs = [l for l in pytesseract.get_languages() if l != "osd"]
    except Exception:
        pass
    if "eng" in langs and "ara" in langs:
        assert picked == "eng"
    else:
        assert picked in langs or picked is None


@pytest.mark.skipif(not ocr_ready, reason="tesseract binary or Python bindings not installed")
def test_extract_pages_auto_ocr_on_image_only_pdf(tmp_path):
    from rca.pdf_ingest import extract_pages

    src = pymupdf.open()
    page = src.new_page()
    page.insert_textbox(
        pymupdf.Rect(72, 72, 520, 300),
        "Auto language selection test sentence for extraction.",
        fontsize=20,
    )
    pix = page.get_pixmap(dpi=150)
    img_pdf = pymupdf.open()
    ip = img_pdf.new_page(width=pix.width, height=pix.height)
    ip.insert_image(ip.rect, stream=pix.tobytes("png"))
    path = tmp_path / "scan.pdf"
    img_pdf.save(str(path))
    src.close()
    img_pdf.close()

    pages, _ = extract_pages(path)  # default ocr_lang="auto"
    assert pages[0].method == "ocr"
    joined = " ".join(pages[0].paragraphs)
    assert "language" in joined or "extraction" in joined


def test_language_is_detected_from_pages_spread_through_the_book(monkeypatch, tmp_path):
    # Regression: the language used to come from the first page only, so a
    # Latin-script cover made a whole Arabic book be OCR'd as English.
    import pymupdf
    from rca import ocr, pdf_ingest

    doc = pymupdf.open()
    for _ in range(12):
        doc.new_page(width=200, height=200)  # no text layer: forces OCR path
    path = tmp_path / "scan.pdf"
    doc.save(str(path))
    seen = {}

    def fake_multi(pixes):
        seen["n"] = len(pixes)
        return "ara"

    used = []
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(ocr, "pick_language_multi", fake_multi)
    monkeypatch.setattr(ocr, "pixmap_to_text", lambda pix, lang="auto": used.append(lang) or "نص عربي كاف للاختبار هنا")
    pdf_ingest.extract_pages(path, allow_ocr=True, ocr_lang="auto")
    assert seen["n"] == 5
    assert set(used) == {"ara"} and len(used) == 12
