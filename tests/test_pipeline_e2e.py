import pymupdf
import pytest

from rca import (
    Assistant,
    EmptyQueryError,
    NoRelevantPassagesError,
    NoTextNoOCRError,
)
from rca.chunking import normalize
from rca.sample import AR_PAGE, EN_PAGES, FONT_PATH, create_sample_pdf


@pytest.fixture()
def assistant():
    # offline keyword engine: tests never download models
    return Assistant(prefer_ml=False)


def test_end_to_end_text_pdf(tmp_path, assistant):
    pdf = tmp_path / "sample.pdf"
    create_sample_pdf(pdf, include_arabic=False)

    report = assistant.add_document(pdf)
    assert report.pages == 4
    assert report.ocr_pages == 0
    assert report.chunks > 0

    answer = assistant.ask("How does sleep affect memory consolidation?")
    assert answer.quotes
    top = answer.quotes[0]
    assert top.page == 1
    assert top.method == "text"
    assert top.score > 0
    assert "sleep" in top.text.lower()

    # quotes are verbatim: the normalized quote must appear in the page's own text
    doc = pymupdf.open(pdf)
    page_text = normalize(doc[0].get_text("text"))
    doc.close()
    assert normalize(top.text) in page_text

    # APA reference built from PDF metadata
    assert answer.references == ["R. Searcher (2024). Sample Research Collection."]

    # explanation exists and is clearly labeled as machine-made
    assert answer.explanation
    assert "sleep" in answer.explanation.lower()
    assert "ليس نصاً من المرجع" in answer.explanation_label[0]
    assert "not source text" in answer.explanation_label[1]

    # offline engine chosen deliberately: no fallback notice
    assert answer.notices == []


def test_question_targets_correct_page(tmp_path, assistant):
    pdf = tmp_path / "sample.pdf"
    create_sample_pdf(pdf, include_arabic=False)
    assistant.add_document(pdf)

    climate = assistant.ask("climate change effects on agriculture and yields")
    assert climate.quotes[0].page == 3

    notes = assistant.ask("handwritten versus typed notes for learning")
    assert notes.quotes[0].page == 4


@pytest.mark.skipif(not FONT_PATH.exists(), reason="Amiri font not bundled")
def test_arabic_page_round_trip(tmp_path, assistant):
    pdf = tmp_path / "sample_ar.pdf"
    assert create_sample_pdf(pdf, include_arabic=True) is True
    report = assistant.add_document(pdf)
    assert report.pages == 5

    answer = assistant.ask("دور الترجمة في نقل المعرفة")
    assert answer.quotes
    assert answer.quotes[0].page == 5

    # verbatim against the page's own extracted text
    doc = pymupdf.open(pdf)
    page_text = normalize(doc[4].get_text("text"))
    doc.close()
    assert normalize(answer.quotes[0].text) in page_text


def test_unrelated_question_gets_polite_error(tmp_path, assistant):
    pdf = tmp_path / "sample.pdf"
    create_sample_pdf(pdf, include_arabic=False)
    assistant.add_document(pdf)

    with pytest.raises(NoRelevantPassagesError) as excinfo:
        assistant.ask("zzqqxx vvwwuu")
    message_ar = excinfo.value.user_message("ar")
    message_en = excinfo.value.user_message("en")
    assert "نعتذر" in message_ar
    assert "حلول مقترحة" in message_ar
    assert "We are sorry" in message_en
    assert "Suggested fixes" in message_en


def test_empty_query_gets_polite_error(assistant):
    with pytest.raises(EmptyQueryError) as excinfo:
        assistant.ask("   ")
    assert "نعتذر" in excinfo.value.user_message("ar")


def test_scanned_pdf_without_ocr_gets_polite_error(tmp_path, assistant):
    # an image-only page: no embedded text at all
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(100, 100, 300, 300), color=(0, 0, 0), fill=(0.2, 0.4, 0.8))
    scanned = tmp_path / "scanned.pdf"
    doc.save(scanned)
    doc.close()

    with pytest.raises(NoTextNoOCRError) as excinfo:
        assistant.add_document(scanned)
    message = excinfo.value.user_message("ar")
    assert "ممسوح ضوئياً" in message
    assert "OCR" in message
    # suggestion text adapts to whether OCR was allowed/available
    assert "حلول مقترحة" in message


def test_sample_paragraph_content_is_synthetic():
    assert len(EN_PAGES) == 4
    assert all(len(page) == 2 for page in EN_PAGES)
    assert len(AR_PAGE) == 2


class _FlipReranker:
    """Deterministic reranker double: ranks candidates by text length."""

    name = "flip"

    def embed_query(self, texts):
        import numpy as np
        return np.ones((len(texts), 1), dtype=np.float32)

    def embed_documents(self, texts):
        import numpy as np
        return np.array([[float(len(t))] for t in texts], dtype=np.float32)


def test_hybrid_rerank_reorders_candidates(tmp_path):
    pdf = tmp_path / "sample.pdf"
    create_sample_pdf(pdf, include_arabic=False)
    assistant = Assistant(prefer_ml=False, reranker=_FlipReranker(), rerank_candidates=5)
    assistant.add_document(pdf)

    plain = Assistant(prefer_ml=False)
    plain.add_document(pdf)
    plain_order = [q.text for q in plain.ask("sleep memory consolidation", top_k=3).quotes]
    hybrid = assistant.ask("sleep memory consolidation", top_k=3)

    assert hybrid.quotes  # still answered
    # reranked by length descending, so the longest candidate leads
    lengths = [len(q.text) for q in hybrid.quotes]
    assert lengths == sorted(lengths, reverse=True)
    # junk rejection survives reranking: the lexical gate runs first
    import pytest
    from rca import NoRelevantPassagesError
    with pytest.raises(NoRelevantPassagesError):
        assistant.ask("zzqqxx vvwwuu")
    assert plain_order[0] != ""  # sanity
