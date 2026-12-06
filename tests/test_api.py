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


def test_unrelated_question_is_a_normal_refusal_not_an_http_error(client):
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    for q in ["zzqqxx vvwwuu", "blockchain smart contract gas fees"]:
        res = c.post("/ask", json={"question": q})
        assert res.status_code == 200, q
        body = res.json()
        assert body["refused"] is True
        assert body["quotes"] == [] and body["explanation"] is None
        err = body["error"]
        assert "نعتذر" in err["ar"] and "We are sorry" in err["en"]
        # suggestions travel in their own list so clients can render them once
        assert "حلول مقترحة" not in err["ar"]
        assert err["suggestions_ar"] and err["suggestions_en"]


def test_answered_question_is_not_marked_refused(client):
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/ask", json={"question": "How does sleep affect memory consolidation?"})
    assert res.status_code == 200
    assert not res.json().get("refused")
    assert res.json()["quotes"]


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


def test_error_payload_has_no_duplicate_suggestions(client):
    # Regression: the UI renders detail plus the suggestions list, so the
    # payload's ar/en fields must not already embed the suggestions.
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/ask", json={"question": "زقزق كلمات بلا أي معنى مفهرس"})
    assert res.status_code == 200 and res.json()["refused"] is True
    detail = res.json()["error"]
    assert detail["suggestions_ar"], "expected suggestions list"
    for s in detail["suggestions_ar"]:
        assert s not in detail["ar"], "suggestion text duplicated inside detail"
    assert "حلول مقترحة" not in detail["ar"]
    assert "Suggested fixes" not in detail["en"]


def test_ask_returns_no_duplicate_quotes(client):
    # Regression: identical passages must not repeat in one answer.
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/ask", json={"question": "How does sleep affect memory consolidation?"})
    assert res.status_code == 200
    texts = [" ".join(q["text"].split()) for q in res.json()["quotes"]]
    assert len(texts) == len(set(texts)), f"duplicate quotes: {texts}"


def test_unrelated_tail_dropped_when_top_hit_dominates(client):
    # The sleep question must not return climate/nutrition passages:
    # when the leader is far ahead, the weak tail is cut.
    c, tmp_path = client
    c.post("/documents", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/ask", json={"question": "How does sleep affect memory consolidation?"})
    assert res.status_code == 200
    quotes = res.json()["quotes"]
    assert quotes, "expected at least the top quote"
    for q in quotes:
        assert "sleep" in q["text"].lower() or "memory" in q["text"].lower(), \
            f"unrelated passage survived: {q['text'][:80]}"


def test_gradual_score_decay_keeps_tail():
    # Near-tie pages are legitimate: no sharp gap, nothing is cut.
    from rca.pipeline import Assistant
    chunk = lambda t: type("C", (), {"file": "f", "page": 1, "text": t,
                                     "para_start": 1, "para_end": 1, "method": "text"})()
    results = [(chunk(f"t{i}"), s) for i, s in enumerate([10.0, 9.0, 8.0, 7.0])]
    kept = Assistant._gap_cut(results, 0.5)
    assert len(kept) == 4
    # sharp gap after the leader: cut there
    results = [(chunk(f"t{i}"), s) for i, s in enumerate([10.0, 4.0, 3.9])]
    kept = Assistant._gap_cut(results, 0.5)
    assert len(kept) == 1


def test_failed_upload_leaves_no_file_and_delete_still_works(client):
    # Regression: a rejected upload used to stay in uploads/, so the next
    # delete (which re-indexes everything) crashed on the broken file.
    c, tmp_path = client
    c.post("/documents", files={"file": ("good.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/documents", files={"file": ("broken.pdf", b"not a pdf", "application/pdf")})
    assert res.status_code == 422
    assert not list((tmp_path / "data" / "uploads").glob("broken*"))
    res = c.delete("/documents/good.pdf")
    assert res.status_code == 200
    assert c.get("/documents").json()["documents"] == []


def test_oversized_upload_is_refused_politely(tmp_path):
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False, max_upload_mb=0.001)
    c = TestClient(create_app(library=lib))
    res = c.post("/documents", files={"file": ("big.pdf", b"%PDF-" + b"x" * 5000, "application/pdf")})
    assert res.status_code == 413
    d = res.json()["detail"]
    assert "نعتذر" in d["ar"] and d["suggestions_ar"]
    assert not list((tmp_path / "data" / "uploads").glob("big*"))


def _wait_job(c, job_id, timeout=30):
    import time
    end = time.time() + timeout
    while time.time() < end:
        body = c.get(f"/documents/jobs/{job_id}").json()
        if body["status"] in ("done", "error"):
            return body
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_background_ingest_job_reports_progress_and_indexes(client):
    c, tmp_path = client
    res = c.post("/documents/jobs", files={"file": ("sample.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    assert res.status_code == 202
    job = _wait_job(c, res.json()["job_id"])
    assert job["status"] == "done"
    assert job["page"] == job["total"] == 4
    assert job["report"]["file"] == "sample.pdf"
    assert c.get("/documents").json()["documents"][0]["file"] == "sample.pdf"
    ans = c.post("/ask", json={"question": "How does sleep affect memory consolidation?"})
    assert ans.status_code == 200 and ans.json()["quotes"]
    assert not list((tmp_path / "data" / "incoming").glob("*/*"))


def test_background_ingest_error_is_polite_and_leaves_library_intact(client):
    c, tmp_path = client
    c.post("/documents", files={"file": ("good.pdf", sample_pdf_bytes(tmp_path), "application/pdf")})
    res = c.post("/documents/jobs", files={"file": ("broken.pdf", b"not a pdf", "application/pdf")})
    job = _wait_job(c, res.json()["job_id"])
    assert job["status"] == "error"
    assert "نعتذر" in job["error"]["ar"] and job["error"]["suggestions_ar"]
    assert [d["file"] for d in c.get("/documents").json()["documents"]] == ["good.pdf"]
    assert not list((tmp_path / "data" / "uploads").glob("broken*"))


def test_unknown_job_and_oversized_job_are_polite(tmp_path):
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False, max_upload_mb=0.001)
    c = TestClient(create_app(library=lib))
    assert c.get("/documents/jobs/nope").status_code == 404
    res = c.post("/documents/jobs", files={"file": ("big.pdf", b"%PDF-" + b"x" * 5000, "application/pdf")})
    assert res.status_code == 413


def test_questions_are_answered_while_a_job_is_processing(tmp_path):
    # The slow extraction must not hold the library lock.
    import threading
    library = Library(data_dir=tmp_path / "data", prefer_ml=False)
    c = TestClient(create_app(library=library))
    pdf = sample_pdf_bytes(tmp_path)
    c.post("/documents", files={"file": ("good.pdf", pdf, "application/pdf")})
    release = threading.Event()
    real = library.assistant.prepare_document

    def slow(path, progress=None):
        release.wait(10)
        return real(path, progress=progress)

    library.assistant.prepare_document = slow
    job_id = c.post("/documents/jobs", files={"file": ("second.pdf", pdf + b"\n", "application/pdf")}).json()["job_id"]
    assert c.get(f"/documents/jobs/{job_id}").json()["status"] in ("queued", "running")
    res = c.post("/ask", json={"question": "How does sleep affect memory consolidation?"})
    assert res.status_code == 200
    release.set()
    assert _wait_job(c, job_id)["status"] == "done"


def test_read_only_blocks_upload_and_delete(tmp_path):
    lib = Library(data_dir=tmp_path / "data", prefer_ml=False)
    client = TestClient(create_app(library=lib, read_only=True))
    assert client.get("/health").json()["read_only"] is True
    r = client.post("/documents", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 403 and "en" in r.json()["detail"]
    r = client.post("/documents/jobs", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 403
    assert client.delete("/documents/sample.pdf").status_code == 403
    assert client.get("/documents").status_code == 200
