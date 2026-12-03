"""The end-to-end assistant: ingest documents, answer research questions."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from .chunking import chunk_pages
from .citations import apa_reference, display_title
from .embeddings import make_embedder
from .errors import EmptyQueryError, NoRelevantPassagesError
from .index import LexicalIndex, VectorIndex
from .pdf_ingest import extract_pages
from .structure import detect_structure
from .summarize import extractive_explanation

_AR_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def _script(text):
    """'ar' when the text contains Arabic-script letters, else 'latin'."""
    return "ar" if _AR_SCRIPT.search(text) else "latin"


EXPLANATION_LABEL = (
    "شرح آلي مستخرج من المقاطع أعلاه، وليس نصاً من المرجع.",
    "Auto-extracted explanation from the passages above (not source text).",
)

NOTICE_STRUCTURE = {
    "outline": (
        "نُظّم هذا الملخص حسب فهرس الكتاب المدمج (الإشارات المرجعية).",
        "This summary is organized by the book's built-in outline (bookmarks)."),
    "toc-page": (
        "نُظّم هذا الملخص حسب صفحة المحتويات المطبوعة في الكتاب.",
        "This summary is organized by the book's printed table of contents."),
    "headings": (
        "نُظّم هذا الملخص حسب العناوين المكتشفة داخل النص.",
        "This summary is organized by headings detected in the text."),
    "pages": (
        "لم يُعثر على فهرس أو عناوين؛ نُظّم هذا الملخص في أقسام ثابتة كل {n} صفحات.",
        "No contents or headings found; this summary uses fixed {n}-page sections."),
}

NOTICE_WHOLE_BOOK = (
    "غطّى هذا الملخص الكتاب كاملاً: مقطعاً رئيسياً من كل قسم (نحو {n} صفحات)، "
    "بترتيب الصفحات. اختيار المقاطع آلي استخلاصي، فراجع الأقسام التي تهمك في "
    "الأصل.",
    "This summary covers the whole book: one key passage per section (about "
    "{n} pages each), in page order. Passage selection is extractive and "
    "automatic, so check the sections you care about in the original.",
)

NOTICE_SUMMARY = (
    "غطّى هذا الملخص الكتاب كاملاً: بضعة مقاطع رئيسية من كل موضوع، "
    "بترتيب الكتاب نفسه. اختيار المقاطع آلي استخلاصي (نص حرفي منتقى، لا إعادة "
    "صياغة)، فراجع الموضوعات التي تهمك في الأصل.",
    "This summary covers the whole book: a few key passages per topic, in the "
    "book's own order. Passage selection is extractive and automatic (verbatim "
    "selection, not a rewrite), so check the topics you care about in the "
    "original.",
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
class SummarySection:
    index: int
    title: str                    # chapter/section title, None for page windows
    page_start: int
    page_end: int
    passages: list                # list[Quote], a few per topic


@dataclass
class DocumentSummary:
    file: str
    pages: int
    sections: list                # list[SummarySection]
    structure: str = "pages"      # outline | toc-page | headings | pages
    reference: str = None         # APA string for the document
    notices: list = field(default_factory=list)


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
        self.titles = {}      # file name -> real title from PDF metadata (or absent)
        self.structures = {}  # file name -> (sections, method) from detect_structure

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
        structure = detect_structure(path, len(pages))
        return Path(path).name, pages, metadata, chunk_pages(pages), structure

    def commit_document(self, prepared):
        """Fast half: add the prepared chunks to the index."""
        name, pages, metadata, chunks, structure = prepared
        self.index.add(chunks)
        self.structures[name] = structure
        self.references[name] = apa_reference(metadata, name)
        title = display_title(metadata)
        if title:
            self.titles[name] = title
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

    def _auto_top_k(self, maximum=15):
        """Scale the answer with the library when the caller does not choose.

        A short paper still gets about 5 quotes; a 200-page book (hundreds
        of chunks) gets 12-15, which fills a 10-20 page Word document.
        """
        return min(5 + len(self.index) // 40, maximum)

    @staticmethod
    def _same_language(results):
        """One language per answer, never mixed.

        The top-ranked passage decides the language; passages in other
        scripts are dropped. Several books may still contribute to one
        answer when they share that language.
        """
        if not results:
            return results
        lang = _script(results[0][0].text)
        return [(chunk, score) for chunk, score in results
                if _script(chunk.text) == lang]

    @staticmethod
    def _explanation_sentences(quotes):
        """More quotes support a longer digest, capped at 8 sentences."""
        return min(3 + len(quotes) // 3, 8)

    def _whole_book_results(self, pages_per_section=10, max_sections=25):
        """Section picks for the largest document (see _section_passages)."""
        if not len(self.index):
            raise NoRelevantPassagesError("")
        by_file = {}
        for chunk in self.index.chunks:
            by_file.setdefault(chunk.file, []).append(chunk)
        file = max(by_file, key=lambda f: len(by_file[f]))
        return self._section_passages(file, pages_per_section, max_sections)

    def _section_passages(self, file, pages_per_section=10, max_sections=25):
        """Pick one central passage per section of one document.

        Sections are fixed page windows (robust for any book, heading
        detection is not trusted). A chunk's centrality is its IDF-weighted
        word overlap with its own section, length-normalized; the best chunk
        per section is kept, in page order. Purely extractive: every picked
        passage is verbatim source text with its page and paragraph.
        """
        chunks = sorted(
            (c for c in self.index.chunks if c.file == file),
            key=lambda c: (c.page, c.chunk_id),
        )
        sections = {}
        for chunk in chunks:
            sections.setdefault((chunk.page - 1) // pages_per_section, []).append(chunk)
        # document frequency across sections, for IDF weighting
        from .chunking import word_count
        import math
        df = {}
        for schunks in sections.values():
            seen = set()
            for chunk in schunks:
                for w in set(chunk.text.lower().split()):
                    if w not in seen:
                        df[w] = df.get(w, 0) + 1
                        seen.add(w)
        n_sections = len(sections)
        idf = {w: math.log(1.0 + n_sections / d) for w, d in df.items()}
        picked = []
        for key in sorted(sections):
            schunks = sections[key]
            section_words = set()
            for chunk in schunks:
                section_words.update(chunk.text.lower().split())
            best, best_score = None, 0.0
            for chunk in schunks:
                words = chunk.text.lower().split()
                shared = {w for w in words if w in section_words}
                score = sum(idf.get(w, 0.0) for w in shared)
                score /= math.sqrt(word_count(chunk.text) or 1)
                if score > best_score:
                    best, best_score = chunk, score
            if best is not None:
                picked.append((best, best_score))
            if len(picked) >= max_sections:
                break
        return picked

    @staticmethod
    def _same_language_majority(results):
        """Whole-book variant: the majority script across sections wins."""
        if not results:
            return results
        langs = [_script(chunk.text) for chunk, _s in results]
        lang = max(set(langs), key=langs.count)
        return [(c, s) for c, s in results if _script(c.text) == lang]

    def ask(self, question, top_k=None, min_score=None, whole_book=False):
        question = (question or "").strip()
        if not question and not whole_book:
            raise EmptyQueryError()
        if whole_book:
            results = self._whole_book_results()
            results = self._same_language_majority(results)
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
            explanation = extractive_explanation(
                question, quotes,
                max_sentences=self._explanation_sentences(quotes),
            ) if question else None
            references = [
                self.references[name]
                for name in dict.fromkeys(q.file for q in quotes)
                if name in self.references
            ]
            notices = list(self.notices)
            notices.append(tuple(
                s.format(n=10) for s in NOTICE_WHOLE_BOOK))
            return Answer(
                question=question,
                quotes=quotes,
                explanation=explanation,
                references=references,
                notices=notices,
            )
        if top_k is None:
            top_k = self._auto_top_k()
        if min_score is None:
            min_score = getattr(self.embedder, "default_min_score", 0.0) or 0.0
        # Fetch beyond top_k so the dedup/gap/language filters can trim
        # without starving the answer.
        candidates = self.rerank_candidates if self.reranker else max(top_k * 2, 20)
        results = self.index.search(question, top_k=candidates, min_score=min_score)
        if not results:
            raise NoRelevantPassagesError(question)
        if self.reranker and self._lexical_uncertain(results):
            results = self._rerank(question, results)
        # Order matters: dedup everything, cut the unrelated tail, keep one
        # language, and only then take the top_k the answer will show.
        results = self._dedup(results, len(results))
        results = self._gap_cut(results, self.rel_drop)
        results = self._same_language(results)
        results = results[:top_k]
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
        explanation = extractive_explanation(
            question, quotes,
            max_sentences=self._explanation_sentences(quotes),
        )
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

    @staticmethod
    def _shorten(text, max_words=80):
        """Trim a passage to whole leading sentences within the word budget.

        Verbatim only: sentences are copied, never rewritten; if the first
        sentence alone exceeds the budget the passage is cut at the budget.
        """
        if len(text.split()) <= max_words:
            return text
        out, count = [], 0
        for sent in re.split(r"(?<=[.!?؟])\s+", text):
            n = len(sent.split())
            if out and count + n > max_words:
                break
            out.append(sent)
            count += n
            if count >= max_words:
                break
        return " ".join(out) if out else " ".join(text.split()[:max_words])

    def summarize(self, file=None, pages_per_section=10, max_sections=25,
                  passages_per_topic=3):
        """Whole-document summary, structured by the book's own topics.

        Topics come from the detected structure (outline, printed contents
        page, headings, or fixed page windows as the fallback; the notice
        says which). Each topic contributes a few central passages, verbatim
        (shortened to whole sentences, never rewritten), each cited with
        page and paragraph, in the book's own order.
        """
        if not len(self.index):
            raise NoRelevantPassagesError("")
        by_file = {}
        for chunk in self.index.chunks:
            by_file.setdefault(chunk.file, []).append(chunk)
        if file is None:
            file = max(by_file, key=lambda f: len(by_file[f]))
        elif file not in by_file:
            raise NoRelevantPassagesError(file)
        chunks = sorted(by_file[file], key=lambda c: (c.page, c.chunk_id))
        pages = max(c.page for c in chunks)
        structure, method = self.structures.get(
            file, ([(None, s) for s in range(1, pages + 1, pages_per_section)],
                    "pages"))
        # IDF across the document for centrality scoring
        import math
        df = {}
        for chunk in chunks:
            for w in set(chunk.text.lower().split()):
                df[w] = df.get(w, 0) + 1
        n_chunks = len(chunks)
        idf = {w: math.log(1.0 + n_chunks / d) for w, d in df.items()}
        from .chunking import word_count

        sections = []
        bounds = [start for _title, start in structure] + [pages + 1]
        for i, (title, start) in enumerate(structure[:max_sections]):
            end = bounds[i + 1] - 1
            schunks = [c for c in chunks if start <= c.page <= end]
            if not schunks:
                continue
            scored = []
            for chunk in schunks:
                words = chunk.text.lower().split()
                score = sum(idf.get(w, 0.0) for w in set(words))
                score /= math.sqrt(word_count(chunk.text) or 1)
                scored.append((chunk, score))
            scored.sort(key=lambda cs: -cs[1])
            picked = sorted(scored[:passages_per_topic],
                            key=lambda cs: (cs[0].page, cs[0].chunk_id))
            sections.append(SummarySection(
                index=len(sections) + 1,
                title=title,
                page_start=start,
                page_end=end,
                passages=[
                    Quote(
                        text=self._shorten(chunk.text),
                        file=chunk.file,
                        page=chunk.page,
                        para_start=chunk.para_start,
                        para_end=chunk.para_end,
                        score=score,
                        method=chunk.method,
                    )
                    for chunk, score in picked
                ],
            ))
        # one language per summary: the majority script across passages wins
        flat = [(q, 1.0) for s in sections for q in s.passages]
        keep = {id(q) for q, _s in self._same_language_majority(flat)}
        sections = [s for s in sections
                    if any(id(q) in keep for q in s.passages)]
        notices = list(self.notices)
        notices.append(tuple(
            s.format(n=pages_per_section) for s in NOTICE_STRUCTURE[method]))
        notices.append(tuple(NOTICE_SUMMARY))
        return DocumentSummary(
            file=file,
            pages=pages,
            sections=sections,
            structure=method,
            reference=self.references.get(file),
            notices=notices,
        )
