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

    def __init__(self, embedder):
        self.embedder = embedder
        self.chunks = []
        self._per_chunk = []  # list of (ids uint64, counts float32)
        self._global_ids = None   # sorted uint64, all chunks concatenated
        self._global_counts = None
        self._global_owner = None  # int32 chunk index per entry
        self._dl = None            # float32 doc length (feature sum) per chunk
        self._df_ids = None        # uint64 unique ids, sorted
        self._df = None            # float32 document frequency per unique id
        self._avgdl = 1.0

    def __len__(self):
        return len(self.chunks)

    def _invalidate(self):
        self._global_ids = None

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
        n_docs = len(self.chunks)
        scores = np.zeros(n_docs, dtype=np.float64)
        k1, b = self.K1, self.B
        token_hit = False
        for hid, is_token in zip(q_ids, token_mask):
            lo = np.searchsorted(self._global_ids, hid)
            hi = np.searchsorted(self._global_ids, hid, side="right")
            if lo >= hi:
                continue
            if is_token:
                token_hit = True
            dpos = np.searchsorted(self._df_ids, hid)
            df = float(self._df[dpos]) if dpos < len(self._df_ids) and self._df_ids[dpos] == hid else 0.0
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            owners = self._global_owner[lo:hi]
            tf = self._global_counts[lo:hi].astype(np.float64)
            dl = self._dl[owners].astype(np.float64)
            denom = tf + k1 * (1.0 - b + b * dl / self._avgdl)
            np.add.at(scores, owners, idf * tf * (k1 + 1.0) / denom)
        if not token_hit:
            # not a single whole question word appears anywhere: refuse to
            # answer from character-gram coincidences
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
