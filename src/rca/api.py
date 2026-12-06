"""HTTP backend for the citation assistant (FastAPI).

The Flutter app (mobile + web) talks to this layer; the search engine
itself stays in Python where Arabic PDF and OCR handling are strongest.

Run:  uvicorn rca.api:app --host 0.0.0.0 --port 8000

Design notes:
- One shared library on disk (RCA_DATA_DIR, default ./rca_data): uploaded
  PDFs are kept under uploads/, the vector index is pickled, and document
  metadata lives in meta.json. Restart-safe.
- Minimal choices: the server picks the best embedder and OCR settings;
  clients only upload documents and ask questions.
- Every expected failure is a structured polite error (Arabic + English +
  numbered suggestions), so the app can show it verbatim.
"""

import json
import os
import shutil
import tempfile
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .errors import FileTooLargeError, NoRelevantPassagesError, RCAError
from .index import VectorIndex
from .pipeline import Assistant

DATA_DIR = Path(os.environ.get("RCA_DATA_DIR", "rca_data"))
PREFER_ML = os.environ.get("RCA_PREFER_ML", "1") != "0"
ALLOW_OCR = os.environ.get("RCA_OCR", "1") != "0"
MAX_UPLOAD_MB = float(os.environ.get("RCA_MAX_UPLOAD_MB", "200"))
RERANK = os.environ.get("RCA_RERANK", "0") == "1"


def _lazy_reranker():
    """Semantic reranker for hybrid mode: loaded only when RCA_RERANK=1.

    The lexical BM25 gate still runs first, so junk rejection is unchanged;
    the reranker only re-sorts real candidates with the e5 model.
    """
    if not RERANK:
        return None
    from .embeddings import STEmbedder
    return STEmbedder()

UPLOADS = DATA_DIR / "uploads"
INDEX_PKL = DATA_DIR / "index.pkl"
META_JSON = DATA_DIR / "meta.json"


class AskRequest(BaseModel):
    question: str
    top_k: int | None = None  # server scales with the library when omitted
    whole_book: bool = False  # cover every section of the largest document


class SummarizeRequest(BaseModel):
    file: str | None = None  # default: the largest document


def _error_payload(err: RCAError):
    return {
        "ar": err.short_message("ar"),
        "en": err.short_message("en"),
        "suggestions_ar": [ar for ar, _en in err.suggestions],
        "suggestions_en": [en for _ar, en in err.suggestions],
    }


class Library:
    """Persistent document library: Assistant plus on-disk state."""

    def __init__(self, data_dir=DATA_DIR, prefer_ml=PREFER_ML, allow_ocr=ALLOW_OCR,
                 max_upload_mb=MAX_UPLOAD_MB):
        self.max_upload_mb = max_upload_mb
        self.jobs = {}
        self._pool = ThreadPoolExecutor(max_workers=1)  # one ingest at a time
        self.data_dir = Path(data_dir)
        self.uploads = self.data_dir / "uploads"
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.reranker = _lazy_reranker()
        self.assistant = Assistant(
            prefer_ml=prefer_ml, allow_ocr=allow_ocr, reranker=self.reranker
        )
        self.meta = {"documents": []}  # [{file, pages, chunks, ocr_pages}]
        self._load()

    @property
    def engine(self):
        return self.assistant.embedder.name

    def _load(self):
        meta_path = self.data_dir / "meta.json"
        index_path = self.data_dir / "index.pkl"
        if meta_path.exists() and index_path.exists():
            try:
                self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
                self.assistant.index = VectorIndex.load(index_path, self.assistant.embedder)
                self.assistant.references = self.meta.get("references", {})
                self.assistant.titles = self.meta.get("titles", {})
                self.assistant.structures = {
                    k: ([tuple(s) for s in v[0]], v[1])
                    for k, v in self.meta.get("structures", {}).items()}
            except Exception:
                # state from a different engine or a damaged file: rebuild from uploads
                self.meta = {"documents": []}
                self._rebuild()

    def _save(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.meta["references"] = self.assistant.references
        self.meta["titles"] = self.assistant.titles
        self.meta["structures"] = self.assistant.structures
        (self.data_dir / "meta.json").write_text(
            json.dumps(self.meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.assistant.index.save(self.data_dir / "index.pkl")

    def _rebuild(self):
        """Re-index every stored upload (used after delete or engine change)."""
        prefer = self.assistant.embedder  # keep the same engine
        self.assistant = Assistant(
            embedder=prefer, allow_ocr=self.assistant.allow_ocr, reranker=self.reranker
        )
        docs = []
        for pdf in sorted(self.uploads.glob("*.pdf")):
            report = self.assistant.add_document(pdf)
            docs.append(report.__dict__)
        self.meta["documents"] = docs
        self._save()

    def documents(self):
        return list(self.meta.get("documents", []))

    def add_pdf(self, filename, data: bytes):
        safe_name = Path(filename).name or "document.pdf"
        if not safe_name.lower().endswith(".pdf"):
            safe_name += ".pdf"
        target = self.uploads / safe_name
        # keep both copies distinct if a different file reuses a name
        n = 1
        while target.exists() and target.read_bytes() != data:
            target = self.uploads / f"{target.stem}-{n}{target.suffix}"
            n += 1
        if len(data) > self.max_upload_mb * 1024 * 1024:
            raise FileTooLargeError(safe_name, self.max_upload_mb)
        existed = target.exists()
        target.write_bytes(data)
        with self.lock:
            try:
                report = self.assistant.add_document(target)
            except Exception:
                # a rejected file must not stay in uploads/: every later
                # delete re-indexes all stored files and would crash on it
                if not existed:
                    target.unlink(missing_ok=True)
                raise
            docs = [d for d in self.meta.get("documents", []) if d["file"] != report.file]
            docs.append(report.__dict__)
            self.meta["documents"] = docs
            self._save()
        return report

    # ---- background ingest -------------------------------------------------
    # The slow part (extraction, OCR) runs outside the library lock, so
    # questions keep working while a big scanned book is processed. The
    # file is staged outside uploads/ until it is indexed, so a delete
    # during ingest cannot re-index (and block on) a half-processed file.

    def start_job(self, filename, data: bytes):
        safe_name = Path(filename).name or "document.pdf"
        if not safe_name.lower().endswith(".pdf"):
            safe_name += ".pdf"
        if len(data) > self.max_upload_mb * 1024 * 1024:
            raise FileTooLargeError(safe_name, self.max_upload_mb)
        final = self.uploads / safe_name
        n = 1
        while final.exists() and final.read_bytes() != data:
            final = self.uploads / f"{final.stem}-{n}{final.suffix}"
            n += 1
        job_id = uuid.uuid4().hex[:12]
        staged_dir = self.data_dir / "incoming" / job_id
        staged_dir.mkdir(parents=True, exist_ok=True)
        staged = staged_dir / final.name
        staged.write_bytes(data)
        self.jobs[job_id] = {
            "job_id": job_id, "status": "queued", "filename": final.name,
            "page": 0, "total": 0,
        }
        self._pool.submit(self._run_job, job_id, staged, final)
        return job_id

    def _run_job(self, job_id, staged, final):
        job = self.jobs[job_id]

        def progress(done, total):
            job["page"], job["total"] = done, total

        job["status"] = "running"
        try:
            prepared = self.assistant.prepare_document(staged, progress=progress)
            with self.lock:
                shutil.move(str(staged), str(final))
                report = self.assistant.commit_document(prepared)
                docs = [d for d in self.meta.get("documents", []) if d["file"] != report.file]
                docs.append(report.__dict__)
                self.meta["documents"] = docs
                self._save()
            job.update(status="done", report=report.__dict__)
        except RCAError as err:
            job.update(status="error", error=_error_payload(err))
        except Exception:
            job.update(status="error", error={
                "ar": "نعتذر منك. حدث خطأ غير متوقع أثناء معالجة الملف.",
                "en": "We are sorry. An unexpected error occurred while processing the file.",
                "suggestions_ar": ["أعد رفع الملف، وجرّب نسخة أخرى منه إن تكرر الخطأ."],
                "suggestions_en": ["Upload the file again, and try another copy if it repeats."],
            })
        finally:
            shutil.rmtree(staged.parent, ignore_errors=True)

    def delete_pdf(self, filename):
        target = self.uploads / Path(filename).name
        if not target.exists():
            return False
        with self.lock:
            target.unlink()
            self._rebuild()
        return True

    def ask(self, question, top_k=None, whole_book=False):
        with self.lock:
            return self.assistant.ask(
                question, top_k=top_k, whole_book=whole_book)

    def summarize(self, file=None):
        with self.lock:
            return self.assistant.summarize(file)


READ_ONLY_ERROR = {
    "ar": "نعتذر منك. هذه نسخة تجريبية عامة للعينة فقط، ولا تقبل رفع الملفات أو حذفها.",
    "en": "We are sorry. This public demo only searches the built-in sample and does not accept uploads or deletions.",
    "suggestions_ar": ["لرفع ملفاتك استخدم التطبيق على جهازك الخاص."],
    "suggestions_en": ["To use your own files, run the app privately on your own computer."],
}


def create_app(library=None, read_only=None):
    if read_only is None:
        read_only = os.environ.get("RCA_READ_ONLY", "").lower() in ("1", "true", "yes")

    app = FastAPI(title="Researcher Citation Assistant API", version="0.2.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    lib = library or Library()

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "engine": lib.engine,
            "reranker": getattr(lib.reranker, "name", None) if lib.reranker else None,
            "documents": len(lib.documents()),
            "read_only": read_only,
        }

    @app.get("/documents")
    def documents():
        return {"documents": lib.documents()}

    @app.post("/documents")
    def upload(file: UploadFile = File(...)):
        if read_only:
            raise HTTPException(status_code=403, detail=READ_ONLY_ERROR)
        limit = int(lib.max_upload_mb * 1024 * 1024)
        data = file.file.read(limit + 1)  # never buffer more than the limit
        try:
            report = lib.add_pdf(file.filename or "document.pdf", data)
        except FileTooLargeError as err:
            raise HTTPException(status_code=413, detail=_error_payload(err))
        except RCAError as err:
            raise HTTPException(status_code=422, detail=_error_payload(err))
        return {"report": report.__dict__, "engine": lib.engine}

    @app.post("/documents/jobs", status_code=202)
    def upload_job(file: UploadFile = File(...)):
        if read_only:
            raise HTTPException(status_code=403, detail=READ_ONLY_ERROR)
        limit = int(lib.max_upload_mb * 1024 * 1024)
        data = file.file.read(limit + 1)
        try:
            job_id = lib.start_job(file.filename or "document.pdf", data)
        except FileTooLargeError as err:
            raise HTTPException(status_code=413, detail=_error_payload(err))
        return {"job_id": job_id}

    @app.get("/documents/jobs/{job_id}")
    def job_status(job_id: str):
        job = lib.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail={
                "ar": "نعتذر منك. لم نجد مهمة الرفع هذه.",
                "en": "We are sorry. That upload job was not found.",
                "suggestions_ar": ["أعد رفع الملف."], "suggestions_en": ["Upload the file again."]})
        out = dict(job)
        if out["status"] == "done":
            out["engine"] = lib.engine
        return out

    @app.delete("/documents/{filename}")
    def delete(filename: str):
        if read_only:
            raise HTTPException(status_code=403, detail=READ_ONLY_ERROR)
        if not lib.delete_pdf(filename):
            raise HTTPException(status_code=404, detail={"ar": "الملف غير موجود.", "en": "File not found."})
        return {"deleted": filename}

    @app.post("/ask")
    def ask(req: AskRequest):
        try:
            answer = lib.ask(req.question, top_k=req.top_k,
                             whole_book=req.whole_book)
        except NoRelevantPassagesError as err:
            # An out-of-document question is a normal outcome, not a client
            # error: answer 200 with an explicit refusal the app shows as the
            # polite apology card. Invalid input (empty question) stays 422.
            return {
                "question": req.question,
                "refused": True,
                "error": _error_payload(err),
                "quotes": [],
                "explanation": None,
                "explanation_label": {"ar": "", "en": ""},
                "references": [],
                "notices": [],
            }
        except RCAError as err:
            raise HTTPException(status_code=422, detail=_error_payload(err))
        return {
            "question": answer.question,
            "quotes": [
                {
                    "text": q.text,
                    "file": q.file,
                    "page": q.page,
                    "paragraph": q.paragraph_label,
                    "score": round(q.score, 4),
                    "method": q.method,
                    "title": lib.assistant.titles.get(q.file),
                }
                for q in answer.quotes
            ],
            "explanation": answer.explanation,
            "explanation_label": {"ar": answer.explanation_label[0], "en": answer.explanation_label[1]},
            "references": answer.references,
            "notices": [{"ar": ar, "en": en} for ar, en in answer.notices],
        }

    @app.post("/summarize")
    def summarize(req: SummarizeRequest):
        if req.file is not None and all(
                d["file"] != req.file for d in lib.documents()):
            raise HTTPException(status_code=404, detail={
                "ar": "الملف غير موجود.", "en": "File not found."})
        try:
            doc = lib.summarize(req.file)
        except RCAError as err:
            raise HTTPException(status_code=422, detail=_error_payload(err))
        return {
            "file": doc.file,
            "title": lib.assistant.titles.get(doc.file),
            "pages": doc.pages,
            "structure": doc.structure,
            "sections": [
                {
                    "index": s.index,
                    "title": s.title,
                    "page_start": s.page_start,
                    "page_end": s.page_end,
                    "passages": [
                        {
                            "text": q.text,
                            "page": q.page,
                            "paragraph": q.paragraph_label,
                            "method": q.method,
                        }
                        for q in s.passages
                    ],
                }
                for s in doc.sections
            ],
            "reference": doc.reference,
            "notices": [{"ar": ar, "en": en} for ar, en in doc.notices],
        }

    return app


app = create_app()
