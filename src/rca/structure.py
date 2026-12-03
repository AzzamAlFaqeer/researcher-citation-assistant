"""Document structure detection: chapters and sections of a book.

Order of attempts, first hit wins:
1. outline  - the PDF's own bookmarks (doc.get_toc()).
2. toc-page - a printed table-of-contents page, parsed into (title, page).
3. headings - large-font short lines inside the text (chapter headings).
4. pages    - fallback: fixed page windows when no structure is found.

The chosen method is reported so the user notice can say which one ran.
Synthetic-data tested only.
"""

import re

import pymupdf

# (title, start_page) with 1-based pages; method is one of the keys above.
Section = tuple  # (str, int)

_MIN_OUTLINE = 2
_MIN_TOC_ENTRIES = 3
_MAX_SECTIONS = 40

_TOC_HEAD = re.compile(r"(contents|table of contents|الفهرس|فهرس|المحتويات)", re.I)
_TOC_LINE = re.compile(r"^(?P<title>.{4,120}?)\s*[.…·\s]{2,}(?P<page>\d{1,4})\s*$")
_CHAPTER_WORD = re.compile(
    r"^(chapter|section|part|الفصل|الباب|باب|الجزء|المبحث)\b", re.I)


def _outline_sections(doc):
    toc = doc.get_toc(simple=True)
    if len(toc) < _MIN_OUTLINE:
        return None
    sections = [(t.strip(), max(1, p)) for _lvl, t, p in toc if t.strip()]
    return sections[:_MAX_SECTIONS] or None


def _toc_page_sections(doc):
    """Parse a printed contents page: lines ending in a page number."""
    for page in doc[: min(15, len(doc))]:
        text = page.get_text("text")
        if not _TOC_HEAD.search(text):
            continue
        entries = []
        for line in text.splitlines():
            m = _TOC_LINE.match(line.strip())
            if m:
                entries.append((m.group("title").strip(), int(m.group("page"))))
        if len(entries) >= _MIN_TOC_ENTRIES:
            return entries[:_MAX_SECTIONS]
    return None


def _heading_sections(doc, max_pages=400):
    """Largest-font short lines across the book, kept in page order."""
    sizes = {}
    candidates = []
    for i, page in enumerate(doc[: min(len(doc), max_pages)]):
        d = page.get_text("dict")
        for block in d.get("blocks", []):
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = "".join(s.get("text", "") for s in spans).strip()
                if not (4 <= len(text) <= 90):
                    continue
                size = max(s.get("size", 0) for s in spans)
                sizes[round(size)] = sizes.get(round(size), 0) + len(text)
                candidates.append((i + 1, size, text))
    if not sizes:
        return None
    # body size = the size carrying the most characters
    body = max(sizes, key=lambda s: sizes[s])
    heads = [
        (page, text) for page, size, text in candidates
        if size >= body * 1.25 and _looks_like_heading(text)
    ]
    if len(heads) < _MIN_TOC_ENTRIES:
        return None
    return [(t, p) for p, t in heads[:_MAX_SECTIONS]]


def _looks_like_heading(text):
    if _CHAPTER_WORD.match(text):
        return True
    # short standalone line without sentence punctuation at the end
    return len(text.split()) <= 10 and not text.endswith((".", "،", ","))


def detect_structure(path, num_pages, pages_per_window=10):
    """Return (sections, method): [(title, start_page)], 'outline' |
    'toc-page' | 'headings' | 'pages'. Never raises."""
    try:
        doc = pymupdf.open(str(path))
    except Exception:
        doc = None
    if doc is not None:
        with doc:
            for method, probe in (("outline", _outline_sections),
                                  ("toc-page", _toc_page_sections),
                                  ("headings", _heading_sections)):
                try:
                    sections = probe(doc)
                except Exception:
                    sections = None
                if sections:
                    return sections, method
    sections = [
        (None, start)
        for start in range(1, num_pages + 1, pages_per_window)
    ]
    return sections[:_MAX_SECTIONS], "pages"
