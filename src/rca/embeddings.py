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

# Arabic search normalization: diacritics (tashkeel, which \w does NOT match,
# so they would split words), tatweel, alef variants, alef maqsura -> ya.
# Quotes keep the original text; only the matching form is normalized.
_AR_STRIP = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
# Persian/Urdu letter forms (ی ک ھ ہ) are common in real Arabic scans and OCR
# output (found on archive.org's text layer of a real 1858 print); fold them
# to the Arabic letters.
_AR_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي",
    "ی": "ي", "ې": "ي", "ک": "ك", "ھ": "ه", "ہ": "ه",
})


def normalize_text(text):
    """Lowercase and normalize Arabic orthography for matching."""
    return _AR_STRIP.sub("", text.lower()).translate(_AR_MAP)

NOTICE_FALLBACK_EMBEDDER = (
    "يعمل البحث حالياً بمحرك معجمي بسيط (تطابق كلمات) لأن sentence-transformers غير متاح؛ "
    "الدقة الدلالية أقل. ثبّت requirements-ml.txt للبحث الدلالي الكامل.",
    "Search is running with a simple lexical matcher because sentence-transformers is "
    "unavailable; semantic quality is lower. Install requirements-ml.txt for full semantic search.",
)


class KeywordEmbedder:
    """Lexical embedder.

    sparse=True: features are exact 64-bit hash ids with counts (used by
    LexicalIndex: no collisions, no dense memory blowup). embed() keeps a
    dense signed-hashing form for tests and small ad-hoc use.
    """

    name = "keyword-v3"
    sparse = True
    default_min_score = 0.0  # BM25: junk scores exactly 0 after the word-match gate

    def __init__(self, dim=8192):
        self.dim = dim

    def _features(self, text):
        tokens = _TOKEN.findall(normalize_text(text))
        feats = list(tokens)
        for tok in tokens:
            for n in (3, 4, 5):
                if len(tok) >= n:
                    feats.extend(tok[i:i + n] for i in range(len(tok) - n + 1))
        return feats

    def _hash(self, feat):
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        return int.from_bytes(digest, "little")

    def sparse_features(self, text):
        """Return (ids uint64 sorted, counts float32) for one text."""
        ids, counts, _mask = self.sparse_query(text)
        return ids, counts

    def sparse_query(self, text):
        """Return (ids, counts, token_mask): whole-word features (namespace
        1) vs character n-gram features (namespace 2). The mask lets the
        index require at least one shared whole word before it calls a
        passage relevant, which keeps substring-only junk questions out."""
        counts = {}
        mask = {}
        for tok in _TOKEN.findall(normalize_text(text)):
            hid = self._hash_prefixed(b"\x01", tok)
            counts[hid] = counts.get(hid, 0.0) + 1.0
            mask[hid] = True
            for n in (3, 4, 5):
                if len(tok) >= n:
                    for i in range(len(tok) - n + 1):
                        gid = self._hash_prefixed(b"\x02", tok[i:i + n])
                        counts[gid] = counts.get(gid, 0.0) + 1.0
                        mask.setdefault(gid, False)
        ids = np.array(sorted(counts), dtype=np.uint64)
        vals = np.array([counts[int(i)] for i in ids], dtype=np.float32)
        tmask = np.array([mask[int(i)] for i in ids], dtype=bool)
        return ids, vals, tmask

    def _hash_prefixed(self, prefix, text):
        digest = hashlib.blake2b(prefix + text.encode("utf-8"), digest_size=8).digest()
        return int.from_bytes(digest, "little")

    def embed(self, texts):
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for feat in self._features(text):
                value = self._hash(feat)
                index = value % self.dim
                sign = 1.0 if (value >> 63) & 1 else -1.0
                out[row, index] += sign
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return out / norms


class STEmbedder:
    name = "sentence-transformers"
    default_min_score = 0.80  # e5 cosine similarities are compressed high

    def __init__(self, model_name="intfloat/multilingual-e5-small"):
        from sentence_transformers import SentenceTransformer  # lazy, optional

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def _encode(self, texts):
        vec = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return np.asarray(vec, dtype=np.float32)

    def embed(self, texts):
        return self._encode(texts)

    def embed_documents(self, texts):
        # e5 models are trained with asymmetric prefixes
        return self._encode(["passage: " + t for t in texts])

    def embed_query(self, texts):
        return self._encode(["query: " + t for t in texts])


def make_embedder(prefer_ml=True, model_name="intfloat/multilingual-e5-small"):
    """Pick the best available embedder. Returns (embedder, notice_or_None)."""
    if prefer_ml:
        try:
            return STEmbedder(model_name), None
        except Exception:
            pass
    return KeywordEmbedder(), NOTICE_FALLBACK_EMBEDDER if prefer_ml else None
