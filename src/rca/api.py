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
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .errors import FileTooLargeError, RCAError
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
    top_k: int = 5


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
            except Exception:
                # state from a different engine or a damaged file: rebuild from uploads
                self.meta = {"documents": []}
                self._rebuild()

    def _save(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.meta["references"] = self.assistant.references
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

    def delete_pdf(self, filename):
        target = self.uploads / Path(filename).name
        if not target.exists():
            return False
        with self.lock:
            target.unlink()
            self._rebuild()
        return True

    def ask(self, question, top_k=5):
        with self.lock:
            return self.assistant.ask(question, top_k=top_k)


def create_app(library=None):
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
        }

    @app.get("/documents")
    def documents():
        return {"documents": lib.documents()}

    @app.post("/documents")
    def upload(file: UploadFile = File(...)):
        limit = int(lib.max_upload_mb * 1024 * 1024)
        data = file.file.read(limit + 1)  # never buffer more than the limit
        try:
            report = lib.add_pdf(file.filename or "document.pdf", data)
        except FileTooLargeError as err:
            raise HTTPException(status_code=413, detail=_error_payload(err))
        except RCAError as err:
            raise HTTPException(status_code=422, detail=_error_payload(err))
        return {"report": report.__dict__, "engine": lib.engine}

    @app.delete("/documents/{filename}")
    def delete(filename: str):
        if not lib.delete_pdf(filename):
            raise HTTPException(status_code=404, detail={"ar": "الملف غير موجود.", "en": "File not found."})
        return {"deleted": filename}

    @app.post("/ask")
    def ask(req: AskRequest):
        try:
            answer = lib.ask(req.question, top_k=req.top_k)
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
                }
                for q in answer.quotes
            ],
            "explanation": answer.explanation,
            "explanation_label": {"ar": answer.explanation_label[0], "en": answer.explanation_label[1]},
            "references": answer.references,
            "notices": [{"ar": ar, "en": en} for ar, en in answer.notices],
        }

    return app


app = create_app()
