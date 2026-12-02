"""Extractive, clearly-marked machine explanation.

Picks the sentences from the top quotes that share the most words with the
question. It never invents text: every sentence is copied from a quote,
and the UI labels the whole block as machine-made, not source text.
"""

import re

_TOKEN = re.compile(r"\w+", re.UNICODE)
_SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+")


def extractive_explanation(question, quotes, max_sentences=3):
    qwords = set(_TOKEN.findall(question.lower()))
    if not qwords:
        return None
    candidates = []
    for quote_rank, quote in enumerate(quotes):
        for sentence in _SENTENCE_END.split(quote.text):
            sentence = sentence.strip()
            if len(sentence) < 20:
                continue
            words = set(_TOKEN.findall(sentence.lower()))
            overlap = len(qwords & words)
            if overlap:
                candidates.append((overlap, quote_rank, sentence))
    # best overlap first; ties keep quote ranking order
    candidates.sort(key=lambda item: (-item[0], item[1]))
    picked, seen = [], set()
    for _overlap, _rank, sentence in candidates:
        if sentence in seen:
            continue
        seen.add(sentence)
        picked.append(sentence)
        if len(picked) >= max_sentences:
            break
    return " ".join(picked) if picked else None
