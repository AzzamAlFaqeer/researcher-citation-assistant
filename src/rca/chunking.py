"""Split page text into paragraphs, then paragraphs into searchable chunks.

Chunks hold about `max_words` words and overlap by `overlap_words` at
paragraph boundaries, and every chunk remembers its file, page and the
paragraph range it came from, which is what makes citations possible.
"""

import re

from .textfix import fix_arabic_visual_text
from .types import Chunk


def word_count(text):
    return len(text.split())


def normalize(text):
    """Recover logical Arabic, then collapse whitespace to single spaces.

    PDF line breaks become spaces, matching how PDF readers copy text, so
    a quote stays verbatim at the word level.
    """
    text = fix_arabic_visual_text(text)
    return re.sub(r"\s+", " ", text).strip()


def split_paragraphs(text):
    """Split raw text (e.g. OCR output) on blank lines into paragraphs."""
    return [normalize(p) for p in re.split(r"\n\s*\n", text) if p.strip()]


def chunk_pages(pages, max_words=350, overlap_words=50):
    """Turn a list of PageText into chunks with citation metadata.

    A single paragraph longer than max_words is kept whole (never split
    mid-paragraph) so quotes stay coherent.
    """
    chunks = []
    cid = 0
    for pg in pages:
        paras = pg.paragraphs
        n = len(paras)
        j = 0
        while j < n:
            start = j
            acc = []
            words = 0
            while j < n and (words == 0 or words + word_count(paras[j]) <= max_words):
                acc.append(paras[j])
                words += word_count(paras[j])
                j += 1
            chunks.append(Chunk(
                text="\n\n".join(acc),
                file=pg.file,
                page=pg.page,
                para_start=start,
                para_end=j - 1,
                chunk_id=cid,
                method=pg.method,
            ))
            cid += 1
            if j >= n:
                break
            # back up whole paragraphs until we carry about overlap_words forward
            overlap = 0
            k = j - 1
            while k > start and overlap < overlap_words:
                overlap += word_count(paras[k])
                k -= 1
            j = max(k + 1, start + 1)  # always make progress
    return chunks
