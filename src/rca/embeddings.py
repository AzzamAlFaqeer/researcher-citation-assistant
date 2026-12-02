"""Text embedders: turn passages and questions into comparable vectors.

Two backends, one protocol:

- STEmbedder: a multilingual sentence-transformers model (real semantic
  search, needs requirements-ml.txt and a model download). Imported lazily
  so the core package never depends on it.
- KeywordEmbedder: fully offline lexical embedder (signed hashing of word
  and character n-gram counts, L2-normalized). No downloads, no model,
  works for any language script. The sign makes unrelated texts average a
  zero score instead of drifting positive from hash collisions, which is
  what lets the pipeline use a real relevance threshold.
"""

import hashlib
import re

import numpy as np

_TOKEN = re.compile(r"\w+", re.UNICODE)

NOTICE_FALLBACK_EMBEDDER = (
    "يعمل البحث حالياً بمحرك معجمي بسيط (تطابق كلمات) لأن sentence-transformers غير متاح؛ "
    "الدقة الدلالية أقل. ثبّت requirements-ml.txt للبحث الدلالي الكامل.",
    "Search is running with a simple lexical matcher because sentence-transformers is "
    "unavailable; semantic quality is lower. Install requirements-ml.txt for full semantic search.",
)


class KeywordEmbedder:
    name = "keyword-v2"

    def __init__(self, dim=8192):
        self.dim = dim

    def _features(self, text):
        tokens = _TOKEN.findall(text.lower())
        feats = list(tokens)
        for tok in tokens:
            for n in (3, 4, 5):
                if len(tok) >= n:
                    feats.extend(tok[i:i + n] for i in range(len(tok) - n + 1))
        return feats

    def embed(self, texts):
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for feat in self._features(text):
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                value = int.from_bytes(digest, "little")
                index = value % self.dim
                sign = 1.0 if (value >> 63) & 1 else -1.0
                out[row, index] += sign
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return out / norms


class STEmbedder:
    name = "sentence-transformers"

    def __init__(self, model_name="intfloat/multilingual-e5-small"):
        from sentence_transformers import SentenceTransformer  # lazy, optional

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def embed(self, texts):
        vec = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return np.asarray(vec, dtype=np.float32)


def make_embedder(prefer_ml=True, model_name="intfloat/multilingual-e5-small"):
    """Pick the best available embedder. Returns (embedder, notice_or_None)."""
    if prefer_ml:
        try:
            return STEmbedder(model_name), None
        except Exception:
            pass
    return KeywordEmbedder(), NOTICE_FALLBACK_EMBEDDER if prefer_ml else None
