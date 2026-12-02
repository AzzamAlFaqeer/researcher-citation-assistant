"""A small persisted vector index over chunks (numpy cosine search).

Deliberately simple: fine for a researcher's personal library (thousands
of chunks) and keeps the dependency footprint at numpy only.
"""

import pickle

import numpy as np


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
        embs = self.embedder.embed([c.text for c in chunks])
        self.chunks.extend(chunks)
        self.matrix = embs if self.matrix is None else np.vstack([self.matrix, embs])

    def search(self, query, top_k=5, min_score=0.0):
        """Return [(chunk, score), ...], best first, only scores > min_score."""
        if self.matrix is None or not self.chunks:
            return []
        q = self.embedder.embed([query])[0]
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
