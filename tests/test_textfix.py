import pymupdf
import pytest

from rca.chunking import normalize
from rca.sample import AR_PAGE, FONT_PATH
from rca.textfix import fix_arabic_visual_text


def test_english_passthrough():
    text = "Sleep plays a central role in memory consolidation."
    assert fix_arabic_visual_text(text) == text


def test_standard_arabic_passthrough():
    text = "تؤدي الترجمة دوراً محورياً في نقل المعرفة"
    assert fix_arabic_visual_text(text) == text


@pytest.mark.skipif(not FONT_PATH.exists(), reason="Amiri font not bundled")
def test_visual_presentation_forms_recovered():
    # writing Arabic into a PDF shapes it into visual-order presentation
    # forms; ingestion must recover the logical text
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(
        pymupdf.Rect(72, 72, 520, 700),
        AR_PAGE[0],
        fontname="amiri",
        fontfile=str(FONT_PATH),
        fontsize=12,
    )
    raw = page.get_text("text")
    doc.close()
    assert raw != AR_PAGE[0], "sanity check: raw extraction should be shaped/reversed"
    assert normalize(raw) == normalize(AR_PAGE[0])
