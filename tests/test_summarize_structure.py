"""Structure detection (outline / toc-page / headings / pages) + /summarize."""

import pymupdf
import pytest
from fastapi.testclient import TestClient

from rca import Assistant
from rca.api import Library, create_app
from rca.structure import detect_structure
from test_scale_language import TOPICS, _para


def make_structured_book(path, pages=60, outline=True, toc_page=False,
                         headings=False, title="Structured Survey"):
    """Synthetic book: 6 chapters x 10 pages, optionally with structure."""
    doc = pymupdf.open()
    doc.set_metadata({"title": title, "author": "T. Estwriter",
                      "creationDate": "D:20240101000000"})
    toc = []
    for i in range(pages):
        chapter = i // 10
        words = TOPICS[chapter]
        page = doc.new_page()
        y = 72
        if i % 10 == 0:
            name = f"Chapter {chapter + 1}: {words[0].title()} Studies"
            toc.append([1, name, i + 1])
            if headings:
                page.insert_textbox(pymupdf.Rect(72, y, 540, y + 40), name,
                                    fontsize=16)
                y += 40
            else:
                page.insert_textbox(pymupdf.Rect(72, y, 540, y + 40),
                                    f"chapter {chapter + 1} continues", fontsize=11)
                y += 20
        for k in range(1, 3):
            page.insert_textbox(pymupdf.Rect(72, y, 540, y + 110),
                                _para(words, i + 1, k), fontsize=11)
            y += 130
    if toc_page:
        page = doc.new_page(0)  # printed contents page first
        lines = ["Contents", ""] + [f"{t} .... {p}" for _l, t, p in toc]
        page.insert_textbox(pymupdf.Rect(72, 72, 540, 700), "\n".join(lines),
                            fontsize=11)
    if outline:
        doc.set_toc(toc)
    doc.save(path)
    doc.close()


def test_outline_detection_and_topic_summary(tmp_path):
    path = tmp_path / "outlined.pdf"
    make_structured_book(path, outline=True)
    sections, method = detect_structure(path, 60)
    assert method == "outline"
    assert sections[0] == ("Chapter 1: Sleep Studies", 1)
    assert len(sections) == 6

    a = Assistant(prefer_ml=False)
    a.add_document(path)
    doc = a.summarize()
    assert doc.structure == "outline"
    assert len(doc.sections) == 6
    # TOC order preserved, chapter titles carried, pages in range
    assert doc.sections[0].title == "Chapter 1: Sleep Studies"
    assert doc.sections[0].page_start == 1
    assert doc.sections[3].title == "Chapter 4: Translation Studies"
    for s in doc.sections:
        assert 1 <= len(s.passages) <= 3  # a few key passages per topic
        for q in s.passages:
            assert s.page_start <= q.page <= s.page_end
            assert q.paragraph_label
            assert len(q.text.split()) <= 90  # shortened, not whole chunks
    # notices name the structure used
    assert any("outline" in en for _ar, en in doc.notices)


def test_toc_page_detection(tmp_path):
    path = tmp_path / "tocpage.pdf"
    make_structured_book(path, outline=False, toc_page=True)
    sections, method = detect_structure(path, 61)
    assert method == "toc-page"
    assert sections[0][0].startswith("Chapter 1")
    a = Assistant(prefer_ml=False)
    a.add_document(path)
    assert a.summarize().structure == "toc-page"


def test_heading_detection(tmp_path):
    path = tmp_path / "headings.pdf"
    make_structured_book(path, outline=False, headings=True)
    sections, method = detect_structure(path, 60)
    assert method == "headings"
    assert any("Chapter 1" in t for t, _p in sections)


def test_fallback_fixed_windows(tmp_path):
    from test_scale_language import make_book
    path = tmp_path / "plain.pdf"
    make_book(path, pages=30)
    sections, method = detect_structure(path, 30)
    assert method == "pages"
    assert sections == [(None, 1), (None, 11), (None, 21)]
    a = Assistant(prefer_ml=False)
    a.add_document(path)
    doc = a.summarize()
    assert doc.structure == "pages"
    assert any("fixed" in en for _ar, en in doc.notices)


def test_passages_are_verbatim(tmp_path):
    path = tmp_path / "outlined.pdf"
    make_structured_book(path, outline=True)
    a = Assistant(prefer_ml=False)
    a.add_document(path)
    doc = a.summarize()
    corpus = " ".join(c.text for c in a.index.chunks)
    for s in doc.sections:
        for q in s.passages:
            assert q.text in corpus  # verbatim: copied, never rewritten


def test_api_summarize(tmp_path):
    path = tmp_path / "outlined.pdf"
    make_structured_book(path, outline=True)
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False)
    lib.add_pdf("outlined.pdf", path.read_bytes())
    client = TestClient(create_app(lib))

    res = client.post("/summarize", json={})
    assert res.status_code == 200
    body = res.json()
    assert body["structure"] == "outline"
    assert body["title"] == "Structured Survey"
    assert body["pages"] == 60
    assert len(body["sections"]) == 6
    sec = body["sections"][0]
    assert sec["title"] == "Chapter 1: Sleep Studies"
    assert 1 <= len(sec["passages"]) <= 3
    assert sec["passages"][0]["page"] >= 1
    assert any("outline" in n["en"] for n in body["notices"])

    res = client.post("/summarize", json={"file": "missing.pdf"})
    assert res.status_code == 404


def test_api_summarize_empty_library(tmp_path):
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False)
    client = TestClient(create_app(lib))
    res = client.post("/summarize", json={})
    assert res.status_code == 422
