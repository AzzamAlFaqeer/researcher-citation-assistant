"""Output scale for books, whole-book coverage, one-language answers, titles."""

import pymupdf
import pytest
from fastapi.testclient import TestClient

from rca import Assistant
from rca.api import Library, create_app
from rca.types import Chunk

# 15 topic families x 10 pages = a 150-page synthetic book. Every word below
# is synthetic filler written for these tests, not from any book.
TOPICS = [
    ("sleep", "memory", "consolidation", "hippocampus"),
    ("nutrition", "cognition", "omega", "flavonoids"),
    ("climate", "agriculture", "rainfall", "yields"),
    ("translation", "knowledge", "manuscripts", "scholars"),
    ("ocean", "currents", "temperature", "plankton"),
    ("vaccines", "immunity", "antibodies", "trials"),
    ("cities", "transport", "commuting", "housing"),
    ("forests", "canopy", "biodiversity", "carbon"),
    ("rivers", "sediment", "flooding", "deltas"),
    ("solar", "panels", "storage", "grids"),
    ("bees", "pollination", "colonies", "pesticides"),
    ("glaciers", "melting", "albedo", "sea"),
    ("markets", "trade", "prices", "merchants"),
    ("printing", "presses", "paper", "readers"),
    ("astronomy", "telescopes", "orbits", "stars"),
]


def _para(words, page, k):
    a, b, c, d = words
    filler = (
        f"{a} and {b} interact through {c} in ways that field studies keep "
        f"mapping, and the {d} record on page {page} paragraph {k} adds one "
        f"more careful observation to that long running account. "
        f"Researchers describe how {a} shapes {b} when {c} varies season to "
        f"season, while the {d} evidence stays consistent across stations. "
        f"This passage therefore treats {a} as the thread and {b} as the "
        f"cloth, with {c} supplying the pattern and {d} the dye."
    )
    return filler


def make_book(path, pages=150, title="A Synthetic Survey of Everything",
              author="T. Estwriter", topics=TOPICS):
    doc = pymupdf.open()
    doc.set_metadata({"title": title, "author": author,
                      "creationDate": "D:20240101000000"})
    for i in range(pages):
        words = topics[(i // 10) % len(topics)]
        page = doc.new_page()
        for k in range(1, 4):
            # insert_textbox wraps within the rect; insert_text would clip
            y = 72 + (k - 1) * 130
            page.insert_textbox(pymupdf.Rect(72, y, 540, y + 120),
                                _para(words, i + 1, k), fontsize=11)
    doc.save(path)
    doc.close()


@pytest.fixture(scope="module")
def book(tmp_path_factory):
    path = tmp_path_factory.mktemp("book") / "survey.pdf"
    make_book(path)
    return path


def test_broad_question_scales_with_corpus(book):
    a = Assistant(prefer_ml=False)
    report = a.add_document(book)
    assert report.pages == 150
    assert report.chunks >= 140  # ~1 chunk per page at ~210 words
    # one topic family spans 60 pages: the old cap of 5 quotes is not enough
    answer = a.ask("sleep memory consolidation hippocampus")
    assert 8 <= len(answer.quotes) <= 15, len(answer.quotes)
    for q in answer.quotes:
        assert 1 <= q.page <= 150
        assert q.paragraph_label
    # explanation cap scales with the quote count (was fixed at 3)
    sentences = [s for s in answer.explanation.split(". ") if s.strip()]
    assert len(sentences) > 3


def test_whole_book_covers_every_section(book):
    a = Assistant(prefer_ml=False)
    a.add_document(book)
    answer = a.ask("", whole_book=True)
    # 150 pages / 10-page sections = 15 key passages, in page order
    assert len(answer.quotes) == 15
    pages = [q.page for q in answer.quotes]
    assert pages == sorted(pages)
    assert pages[0] <= 10 and pages[-1] >= 141
    # every section contributes, each quote cited with its page
    assert len({(p - 1) // 10 for p in pages}) == 15
    assert any("يغطّي" in ar or "whole book" in en for ar, en in answer.notices)
    assert answer.references == [
        "T. Estwriter (2024). A Synthetic Survey of Everything."]


def test_whole_book_explanation_uses_question(book):
    a = Assistant(prefer_ml=False)
    a.add_document(book)
    answer = a.ask("sleep memory", whole_book=True)
    assert answer.explanation


def _chunk(text, file, page, cid):
    return Chunk(text=text, file=file, page=page, para_start=0, para_end=0,
                 chunk_id=cid, method="text")


def test_answer_never_mixes_languages():
    a = Assistant(prefer_ml=False)
    a.index.add([
        _chunk("DNA sequencing transformed modern biology labs everywhere.",
               "en-book.pdf", 3, 0),
        _chunk("أحدثت تقنية DNA ثورة في مختبرات الأحياء الحديثة في كل مكان.",
               "ar-book.pdf", 7, 1),
    ])
    answer = a.ask("DNA")
    scripts = {any('\u0600' <= ch <= '\u06ff' for ch in q.text)
               for q in answer.quotes}
    assert answer.quotes
    assert len(scripts) == 1  # one script only, whichever ranked first


def test_multi_book_answer_allowed_within_one_language():
    a = Assistant(prefer_ml=False)
    a.index.add([
        _chunk("تلعب الذاكرة دوراً محورياً في التعلم العميق لدى الطلاب.",
               "ar-one.pdf", 2, 0),
        _chunk("تتعزز الذاكرة بالمراجعة المتباعدة والنوم الكافي ليلاً.",
               "ar-two.pdf", 9, 1),
    ])
    answer = a.ask("الذاكرة")
    files = {q.file for q in answer.quotes}
    assert files == {"ar-one.pdf", "ar-two.pdf"}


def test_title_from_metadata_and_fallback(tmp_path):
    a = Assistant(prefer_ml=False)
    titled = tmp_path / "titled.pdf"
    make_book(titled, pages=3)
    a.add_document(titled)
    assert a.titles["titled.pdf"] == "A Synthetic Survey of Everything"
    plain = tmp_path / "plain.pdf"
    make_book(plain, pages=3, title="", author="")
    a.add_document(plain)
    assert "plain.pdf" not in a.titles  # no metadata title: app uses filename


def test_api_returns_titles_and_whole_book(tmp_path):
    book = tmp_path / "survey.pdf"
    make_book(book)
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False)
    lib.add_pdf("survey.pdf", book.read_bytes())
    client = TestClient(create_app(lib))

    res = client.post("/ask", json={"question": "sleep memory consolidation"})
    assert res.status_code == 200
    body = res.json()
    assert len(body["quotes"]) > 5
    assert body["quotes"][0]["title"] == "A Synthetic Survey of Everything"

    res = client.post("/ask", json={"question": "", "whole_book": True})
    assert res.status_code == 200
    body = res.json()
    assert len(body["quotes"]) == 15
    pages = [q["page"] for q in body["quotes"]]
    assert pages == sorted(pages)
    assert any("whole book" in n["en"] for n in body["notices"])

    # titles persist across a restart
    lib2 = Library(data_dir=tmp_path / "data", prefer_ml=False)
    assert lib2.assistant.titles["survey.pdf"] == "A Synthetic Survey of Everything"
