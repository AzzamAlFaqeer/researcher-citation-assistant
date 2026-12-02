import io

import pytest
from fastapi.testclient import TestClient

from rca.api import Library, create_app
from rca.sample import create_sample_pdf


@pytest.fixture()
def client(tmp_path):
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False)
    return TestClient(create_app(library=lib)), tmp_path


def sample_pdf_bytes(tmp_path):
    pdf = tmp_path / "sample.pdf"
    create_sample_pdf(pdf, include_arabic=False)
    return pdf.read_bytes()


def test_health(client):
    c, _ = client
    res = c.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["engine"] == "keyword-v3"
    assert body["documents"] == 0


def test_upload_ask_list_delete(client):
    c, tmp_path = client
    res = c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    assert res.status_code == 200
    report = res.json()["report"]
    assert report["pages"] == 4
    assert report["chunks"] > 0

    docs = c.get("/documents").json()["documents"]
    assert len(docs) == 1 and docs[0]["file"] == "sample.pdf"

    res = c.post("/ask", json={"question": "How does sleep affect memory consolidation?"})
    assert res.status_code == 200
    body = res.json()
    assert body["quotes"][0]["page"] == 1
    assert body["quotes"][0]["paragraph"]
    assert body["references"] == ["R. Searcher (2024). Sample Research Collection."]
    assert body["explanation"]
    assert "ليس نصاً من المرجع" in body["explanation_label"]["ar"]

    res = c.delete("/documents/sample.pdf")
    assert res.status_code == 200
    assert c.get("/documents").json()["documents"] == []
    assert c.get("/health").json()["documents"] == 0


def test_polite_error_on_empty_question(client):
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/ask", json={"question": "   "})
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert "نعتذر" in detail["ar"]
    assert "We are sorry" in detail["en"]
    assert detail["suggestions_ar"] and detail["suggestions_en"]


def test_polite_error_on_unrelated_question(client):
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/ask", json={"question": "zzqqxx vvwwuu"})
    assert res.status_code == 422
    assert "حلول مقترحة" in res.json()["detail"]["ar"]


def test_polite_error_on_bad_upload(client):
    c, _ = client
    res = c.post("/documents", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert res.status_code == 422
    res = c.post("/documents", files={"file": ("broken.pdf", b"not a pdf", "application/pdf")})
    assert res.status_code == 422
    assert "نعتذر" in res.json()["detail"]["ar"]


def test_delete_missing_file(client):
    c, _ = client
    assert c.delete("/documents/nope.pdf").status_code == 404


def test_library_survives_restart(client):
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    # simulate a restart: a new Library over the same data dir
    lib2 = Library(data_dir=tmp_path / "data", prefer_ml=False)
    assert len(lib2.documents()) == 1
    answer = lib2.ask("sleep and memory")
    assert answer.quotes[0].page == 1
