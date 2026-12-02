"""A small persisted vector index over chunks (numpy cosine search).

Deliberately simple: fine for a researcher's personal library (thousands
of chunks) and keeps the dependency footprint at numpy only.
"""

import math
import pickle

import numpy as np


class LexicalIndex:
    """Exact sparse index for KeywordEmbedder with BM25 ranking.

    Sorted feature-id arrays, exact term frequencies, document frequency
    and length normalization (k1=1.5, b=0.75). BM25 beats raw cosine here
    because quotes are long: cosine dilutes rare shared terms in chunk
    length, which benchmark showed as low page-hit rates on full books.
    """

    K1 = 1.5
    B = 0.75

    def __init__(self, embedder, fuzzy=True):
        self.embedder = embedder
        self.fuzzy = fuzzy  # tolerate single-character OCR errors in query words
        self.chunks = []
        self._per_chunk = []  # list of (ids uint64, counts float32)
        self._global_ids = None   # sorted uint64, all chunks concatenated
        self._global_counts = None
        self._global_owner = None  # int32 chunk index per entry
        self._dl = None            # float32 doc length (feature sum) per chunk
        self._df_ids = None        # uint64 unique ids, sorted
        self._df = None            # float32 document frequency per unique id
        self._avgdl = 1.0
        self._vocab_by_len = None  # lazy: vocabulary bucketed by token length

    def __len__(self):
        return len(self.chunks)

    def _invalidate(self):
        self._global_ids = None
        self._vocab_by_len = None

    def _vocabulary(self):
        """Distinct whole tokens in the index, bucketed by length (lazy).

        Rebuilt from the chunks so save/load needs no schema change. Only
        used by fuzzy matching, never on the exact path.
        """
        if self._vocab_by_len is None:
            from .embeddings import _TOKEN, normalize_text
            by_len = {}
            for chunk in self.chunks:
                for tok in set(_TOKEN.findall(normalize_text(chunk.text))):
                    if len(tok) >= 4:
                        by_len.setdefault(len(tok), set()).add(tok)
            self._vocab_by_len = by_len
        return self._vocab_by_len

    @staticmethod
    def _within_one_edit(a, b):
        """True when b is a with at most one substitute/insert/delete."""
        la, lb = len(a), len(b)
        if abs(la - lb) > 1:
            return False
        i = j = edits = 0
        while i < la and j < lb:
            if a[i] == b[j]:
                i += 1
                j += 1
            else:
                edits += 1
                if edits > 1:
                    return False
                if la == lb:
                    i += 1
                    j += 1
                elif la < lb:
                    j += 1
                else:
                    i += 1
        edits += (la - i) + (lb - j)
        return edits <= 1

    def _fuzzy_variants(self, token, limit=3):
        """Vocabulary tokens within one edit of `token` (OCR noise model)."""
        by_len = self._vocabulary()
        out = []
        for ln in (len(token), len(token) - 1, len(token) + 1):
            for cand in by_len.get(ln, ()):
                if self._within_one_edit(token, cand):
                    out.append(cand)
                    if len(out) >= limit:
                        return out
        return out

    def add(self, chunks):
        chunks = list(chunks)
        if not chunks:
            return
        for chunk in chunks:
            ids, counts = self.embedder.sparse_features(chunk.text)
            self.chunks.append(chunk)
            self._per_chunk.append((ids, counts))
        self._invalidate()

    def _rebuild(self):
        if self._global_ids is not None:
            return
        n = len(self._per_chunk)
        if not n:
            self._global_ids = np.array([], dtype=np.uint64)
            self._global_counts = np.array([], dtype=np.float32)
            self._global_owner = np.array([], dtype=np.int32)
            self._dl = np.array([], dtype=np.float32)
            self._df_ids = np.array([], dtype=np.uint64)
            self._df = np.array([], dtype=np.float32)
            return
        ids = np.concatenate([c[0] for c in self._per_chunk])
        counts = np.concatenate([c[1] for c in self._per_chunk])
        owner = np.concatenate(
            [np.full(len(c[0]), i, dtype=np.int32) for i, c in enumerate(self._per_chunk)])
        order = np.lexsort((owner, ids))
        self._global_ids = ids[order]
        self._global_counts = counts[order]
        self._global_owner = owner[order]
        self._dl = np.array([float(c[1].sum()) for c in self._per_chunk], dtype=np.float32)
        self._avgdl = float(self._dl.mean()) or 1.0
        # document frequency: distinct owners per feature id
        pair_change = np.concatenate(
            [[True],
             (self._global_ids[1:] != self._global_ids[:-1])
             | (self._global_owner[1:] != self._global_owner[:-1])])
        self._df_ids, df = np.unique(self._global_ids[pair_change], return_counts=True)
        self._df = df.astype(np.float32)

    def search(self, query, top_k=5, min_score=0.0):
        if not self.chunks:
            return []
        self._rebuild()
        q_ids, _qc, token_mask = self.embedder.sparse_query(query)
        if len(q_ids) == 0:
            return []

        # fuzzy pass: query words absent from the vocabulary (typical for OCR
        # noise) are retried against vocabulary words within one edit, at
        # reduced weight. Exact behaviour is untouched when every word hits.
        fuzzy_ids = []  # (hashed whole-word id,)
        fuzzy_tokens = 0
        if self.fuzzy:
            from .embeddings import _TOKEN, normalize_text
            for tok in set(_TOKEN.findall(normalize_text(query))):
                if len(tok) < 5:
                    continue  # short words: too many false near-neighbours
                hid = self.embedder._hash_prefixed(b"\x01", tok)
                lo = np.searchsorted(self._global_ids, hid)
                if lo < len(self._global_ids) and self._global_ids[lo] == hid:
                    continue  # exact hit, no fuzzy needed
                variants = self._fuzzy_variants(tok)
                if variants:
                    fuzzy_tokens += 1
                    for cand in variants:
                        fuzzy_ids.append(self.embedder._hash_prefixed(b"\x01", cand))

        n_docs = len(self.chunks)
        scores = np.zeros(n_docs, dtype=np.float64)
        k1, b = self.K1, self.B
        token_hit = False

        def score_id(hid, weight):
            lo = np.searchsorted(self._global_ids, hid)
            hi = np.searchsorted(self._global_ids, hid, side="right")
            if lo >= hi:
                return False
            dpos = np.searchsorted(self._df_ids, hid)
            df = float(self._df[dpos]) if dpos < len(self._df_ids) and self._df_ids[dpos] == hid else 0.0
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            owners = self._global_owner[lo:hi]
            tf = self._global_counts[lo:hi].astype(np.float64)
            dl = self._dl[owners].astype(np.float64)
            denom = tf + k1 * (1.0 - b + b * dl / self._avgdl)
            np.add.at(scores, owners, weight * idf * tf * (k1 + 1.0) / denom)
            return True

        for hid, is_token in zip(q_ids, token_mask):
            hit = score_id(hid, 1.0)
            if hit and is_token:
                token_hit = True
        for hid in fuzzy_ids:
            score_id(hid, 0.6)
        if not token_hit and fuzzy_tokens < 2:
            # not a single whole question word appears anywhere (exactly, or
            # at least twice within one OCR-ish edit): refuse to answer from
            # character-gram coincidences
            return []
        order = np.argsort(-scores)[:top_k]
        return [
            (self.chunks[int(i)], float(scores[i]))
            for i in order
            if scores[i] > min_score
        ]

    def save(self, path):
        with open(path, "wb") as fh:
            pickle.dump(
                {"chunks": self.chunks, "per_chunk": self._per_chunk,
                 "embedder": self.embedder.name},
                fh,
            )

    @classmethod
    def load(cls, path, embedder):
        with open(path, "rb") as fh:
            data = pickle.load(fh)
        if data["embedder"] != embedder.name:
            raise ValueError(
                f"Index was built with embedder '{data['embedder']}' but the current "
                f"embedder is '{embedder.name}'. Rebuild the index."
            )
        idx = cls(embedder)
        idx.chunks = data["chunks"]
        idx._per_chunk = data["per_chunk"]
        idx._invalidate()
        return idx


class VectorIndex:
    def __init__(self, embedder):
        self.embedder = embedder
        self.chunks = []
        self.matrix = None

    def __len__(self):
        return len(self.chunks)

    def add(self, chunks):
        chunks = list(chunks)
        if not chunks:
            return
        encode = getattr(self.embedder, "embed_documents", self.embedder.embed)
        embs = encode([c.text for c in chunks])
        self.chunks.extend(chunks)
        self.matrix = embs if self.matrix is None else np.vstack([self.matrix, embs])

    def search(self, query, top_k=5, min_score=0.0):
        """Return [(chunk, score), ...], best first, only scores > min_score."""
        if self.matrix is None or not self.chunks:
            return []
        encode = getattr(self.embedder, "embed_query", self.embedder.embed)
        q = encode([query])[0]
        scores = self.matrix @ q
        order = np.argsort(-scores)[:top_k]
        return [
            (self.chunks[int(i)], float(scores[i]))
            for i in order
            if scores[i] > min_score
        ]

    def save(self, path):
        with open(path, "wb") as fh:
            pickle.dump(
                {"chunks": self.chunks, "matrix": self.matrix, "embedder": self.embedder.name},
                fh,
            )

    @classmethod
    def load(cls, path, embedder):
        with open(path, "rb") as fh:
            data = pickle.load(fh)
        if data["embedder"] != embedder.name:
            raise ValueError(
                f"Index was built with embedder '{data['embedder']}' but the current "
                f"embedder is '{embedder.name}'. Rebuild the index."
            )
        idx = cls(embedder)
        idx.chunks = data["chunks"]
        idx.matrix = data["matrix"]
        return idx
