"""The end-to-end assistant: ingest documents, answer research questions."""

from dataclasses import dataclass, field
from pathlib import Path

from .chunking import chunk_pages
from .citations import apa_reference
from .embeddings import make_embedder
from .errors import EmptyQueryError, NoRelevantPassagesError
from .index import LexicalIndex, VectorIndex
from .pdf_ingest import extract_pages
from .summarize import extractive_explanation

EXPLANATION_LABEL = (
    "شرح آلي مستخرج من المقاطع أعلاه، وليس نصاً من المرجع.",
    "Auto-extracted explanation from the passages above (not source text).",
)

NOTICE_OCR_USED = (
    "قُرئت {n} صفحة عبر OCR؛ اقتباسات هذه الصفحات قد تحوي أخطاء تعرّف ضوئي، "
    "فراجعها مع صورة الصفحة الأصلية قبل اعتمادها.",
    "{n} page(s) were read through OCR; quotes from these pages may contain "
    "recognition errors, so check them against the original page image before citing.",
)


@dataclass
class Quote:
    text: str
    file: str
    page: int            # 1-based
    para_start: int      # 0-based paragraph index on the page
    para_end: int
    score: float
    method: str = "text"  # "text" or "ocr"

    @property
    def paragraph_label(self):
        """1-based paragraph label for display, e.g. '2' or '2-4'."""
        first = self.para_start + 1
        last = self.para_end + 1
        return str(first) if first == last else f"{first}-{last}"


@dataclass
class IngestReport:
    file: str
    pages: int
    ocr_pages: int
    chunks: int


@dataclass
class Answer:
    question: str
    quotes: list                      # list[Quote]
    explanation: str = None           # machine-made, see explanation_label
    explanation_label: tuple = EXPLANATION_LABEL
    references: list = field(default_factory=list)   # APA strings
    notices: list = field(default_factory=list)      # list of (ar, en)


class Assistant:
    """Minimal-choice API: add_document() then ask(). Sane defaults only."""

    def __init__(self, embedder=None, allow_ocr=True, ocr_lang="auto", prefer_ml=True,
                 reranker=None, rerank_candidates=20, rerank_ratio=1.5,
                 rel_drop=0.5):
        self.notices = []
        if embedder is None:
            embedder, notice = make_embedder(prefer_ml=prefer_ml)
            if notice:
                self.notices.append(notice)
        self.embedder = embedder
        self.reranker = reranker  # optional semantic re-ranker (e.g. STEmbedder)
        self.rerank_candidates = rerank_candidates
        self.rerank_ratio = rerank_ratio
        self.rel_drop = rel_drop  # tail cut: drop results below rel_drop x previous
        if getattr(embedder, "sparse", False):
            self.index = LexicalIndex(embedder)
        else:
            self.index = VectorIndex(embedder)
        self.allow_ocr = allow_ocr
        self.ocr_lang = ocr_lang
        self.references = {}  # file name -> APA string

    def _lexical_uncertain(self, results):
        """True when the BM25 leader is not clearly ahead of the runner-up.

        Round 6 measured why this gate exists: e5 reranking every question
        dropped verbatim-keyword top1 from 1.0 to 0.271 (pure semantic sort)
        and 0.604 (RRF blend). When the lexical leader is confident, keep it;
        when the leaders are close (typical for paraphrase questions), the
        semantic vote decides.
        """
        if len(results) < 2:
            return False
        return results[0][1] < self.rerank_ratio * results[1][1]

    def _rerank(self, question, results):
        """Blend lexical and semantic candidate ranks (reciprocal rank fusion).

        The BM25/whole-word gate already ran inside index.search, so junk
        rejection survives. Pure semantic re-sort was tried first and dropped
        verbatim-keyword questions from top1 1.0 to 0.271 (round 6): e5
        spreads near-identical semantic scores across lexically very different
        pages. RRF keeps both signals: a candidate must rank well in SOME list
        to win, and ranking well in both is better.
        """
        import numpy as np

        q = self.reranker.embed_query([question])[0]
        docs = self.reranker.embed_documents([chunk.text for chunk, _s in results])
        sem = docs @ q
        k = 60.0
        rrf = np.zeros(len(results))
        for rank, i in enumerate(np.argsort(-sem)):
            rrf[int(i)] += 1.0 / (k + rank + 1)
        for rank in range(len(results)):  # results arrive BM25-sorted
            rrf[rank] += 1.0 / (k + rank + 1)
        order = np.argsort(-rrf)
        return [(results[int(i)][0], float(rrf[i])) for i in order]

    def prepare_document(self, path, progress=None):
        """Slow, read-only half of ingestion (extraction + OCR + chunking).

        Safe to run outside any lock; nothing is added to the index yet.
        """
        pages, metadata = extract_pages(
            path, allow_ocr=self.allow_ocr, ocr_lang=self.ocr_lang, progress=progress)
        return Path(path).name, pages, metadata, chunk_pages(pages)

    def commit_document(self, prepared):
        """Fast half: add the prepared chunks to the index."""
        name, pages, metadata, chunks = prepared
        self.index.add(chunks)
        self.references[name] = apa_reference(metadata, name)
        ocr_pages = sum(1 for pg in pages if pg.method == "ocr")
        if ocr_pages:
            self.notices.append(tuple(s.format(n=ocr_pages) for s in NOTICE_OCR_USED))
        return IngestReport(file=name, pages=len(pages), ocr_pages=ocr_pages, chunks=len(chunks))

    def add_document(self, path):
        return self.commit_document(self.prepare_document(path))

    @staticmethod
    def _gap_cut(results, rel_drop):
        """Drop the tail after the first sharp score fall.

        A question about sleep should not return climate passages just
        because they share a few words: when a result scores below
        rel_drop times the previous result, it and everything after it
        are unrelated padding. Gradual decays (near-tie pages) survive.
        """
        if not rel_drop or len(results) < 2:
            return results
        kept = [results[0]]
        for chunk, score in results[1:]:
            if score < rel_drop * kept[-1][1]:
                break
            kept.append((chunk, score))
        return kept

    @staticmethod
    def _dedup(results, top_k):
        """Drop repeated passages (same file, page and text), keep ranking."""
        seen = set()
        unique = []
        for chunk, score in results:
            key = (chunk.file, chunk.page, " ".join(chunk.text.split()))
            if key in seen:
                continue
            seen.add(key)
            unique.append((chunk, score))
            if len(unique) >= top_k:
                break
        return unique

    def ask(self, question, top_k=5, min_score=None):
        question = (question or "").strip()
        if not question:
            raise EmptyQueryError()
        if min_score is None:
            min_score = getattr(self.embedder, "default_min_score", 0.0) or 0.0
        results = self.index.search(
            question,
            top_k=self.rerank_candidates if self.reranker else top_k,
            min_score=min_score,
        )
        if not results:
            raise NoRelevantPassagesError(question)
        if self.reranker and self._lexical_uncertain(results):
            results = self._rerank(question, results)
        results = self._dedup(results, top_k)
        results = self._gap_cut(results, self.rel_drop)
        quotes = [
            Quote(
                text=chunk.text,
                file=chunk.file,
                page=chunk.page,
                para_start=chunk.para_start,
                para_end=chunk.para_end,
                score=score,
                method=chunk.method,
            )
            for chunk, score in results
        ]
        explanation = extractive_explanation(question, quotes)
        references = [
            self.references[name]
            for name in dict.fromkeys(q.file for q in quotes)
            if name in self.references
        ]
        return Answer(
            question=question,
            quotes=quotes,
            explanation=explanation,
            references=references,
            notices=list(self.notices),
        )
