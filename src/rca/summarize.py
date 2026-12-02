"""Extractive, clearly-marked machine explanation.

Picks the sentences from the top quotes that best cover the question's
content words. It never invents text: every sentence is copied from a
quote, and the UI labels the whole block as machine-made, not source text.

Scoring: matched question words are weighted by how rare they are inside
the retrieved passages (a distinctive term counts more than a word that
appears everywhere), normalized by sentence length so long rambling
sentences do not win by accident. Picked sentences are emitted in source
order (best quote first, original sentence order inside each quote), at
most one per quote, so the summary reads as a coherent digest rather than
three near-identical lines from the same passage.
"""

import math
import re

_TOKEN = re.compile(r"\w+", re.UNICODE)
_SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+")


def _words(text):
    return set(_TOKEN.findall(text.lower()))


def extractive_explanation(question, quotes, max_sentences=3):
    qwords = _words(question)
    if not qwords:
        return None

    # word rarity across the retrieved passages: distinctive terms weigh more
    doc_words = [_words(q.text) for q in quotes]
    n_docs = len(doc_words)
    df = {}
    for words in doc_words:
        for w in words:
            df[w] = df.get(w, 0) + 1
    weight = {w: math.log(1.0 + n_docs / (1.0 + df.get(w, 0))) for w in qwords}

    candidates = []
    for quote_rank, quote in enumerate(quotes):
        for pos, sentence in enumerate(_SENTENCE_END.split(quote.text)):
            sentence = sentence.strip()
            if len(sentence) < 20:
                continue
            words = _words(sentence)
            hit = words & qwords
            if not hit:
                continue
            score = sum(weight[w] for w in hit) / math.sqrt(len(words) or 1)
            candidates.append((score, quote_rank, pos, sentence))
    if not candidates:
        return None

    # best sentence per quote, then take the best-scoring quotes
    best_per_quote = {}
    for score, rank, pos, sentence in candidates:
        if rank not in best_per_quote or score > best_per_quote[rank][0]:
            best_per_quote[rank] = (score, pos, sentence)
    chosen = sorted(best_per_quote.items(), key=lambda kv: -kv[1][0])[:max_sentences]

    # emit in source order so the digest reads naturally
    picked = [sentence for _rank, (_score, pos, sentence) in sorted(
        chosen, key=lambda kv: (kv[0], kv[1][1]))]
    return " ".join(picked)
