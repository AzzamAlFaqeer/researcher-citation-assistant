import pytest
from rca.index import LexicalIndex
from rca.embeddings import KeywordEmbedder
from rca.types import Chunk


def _idx(fuzzy=True):
    idx = LexicalIndex(KeywordEmbedder(), fuzzy=fuzzy)
    idx.add([
        Chunk("sleep consolidates declarative memory during the night hours", "a.pdf", 1, 0, 0),
        Chunk("the weather forecast predicts rain over the coastal regions", "a.pdf", 2, 0, 0),
    ])
    return idx


def test_fuzzy_tolerates_single_ocr_error():
    # OCR read "consolidates" as "consolidotes" and "memory" as "mamory"
    res = _idx().search("sleep consolidotes mamory night")
    assert res and res[0][0].page == 1


def test_fuzzy_off_refuses_all_corrupted_words():
    # no query word appears in the index at all: exact mode refuses
    assert _idx(fuzzy=False).search("consolidotes mamory durante") == []


def test_fuzzy_answers_when_two_words_are_near_matches():
    res = _idx().search("consolidotes mamory durante")
    assert res and res[0][0].page == 1


def test_junk_still_refused_with_fuzzy():
    for junk in ("qxzj kjwvh blorp znq", "wvqzf jxk plmk rdts", "qzxwvj klmnp bhfdg"):
        assert _idx().search(junk) == []


def test_exact_queries_unchanged():
    a = _idx(fuzzy=True).search("sleep memory night")
    b = _idx(fuzzy=False).search("sleep memory night")
    assert [r[0].page for r in a] == [r[0].page for r in b]
    assert [round(r[1], 6) for r in a] == [round(r[1], 6) for r in b]


def test_within_one_edit():
    f = LexicalIndex._within_one_edit
    assert f("memory", "mamory") and f("memory", "memor") and f("memory", "memoryy")
    assert not f("memory", "mxmxrx") and not f("memory", "mem") and f("abc", "abc")


def test_confident_lexical_leader_skips_semantic_rerank():
    from rca import Assistant
    from rca.types import Chunk
    from rca.embeddings import KeywordEmbedder
    from rca.index import LexicalIndex

    class RecordingReranker:
        name = "rec"
        calls = 0

        def embed_query(self, texts):
            import numpy as np
            self.calls += 1
            return np.ones((len(texts), 1), dtype=np.float32)

        def embed_documents(self, texts):
            import numpy as np
            return np.ones((len(texts), 1), dtype=np.float32)

    rr = RecordingReranker()
    a = Assistant(embedder=KeywordEmbedder(), reranker=rr, rerank_ratio=1.5)
    a.index = LexicalIndex(a.embedder)
    a.index.add([
        Chunk("hippocampus consolidates declarative memory traces", "a.pdf", 1, 0, 0),
        Chunk("the weather forecast predicts rain over the coast", "a.pdf", 2, 0, 0),
    ])
    res = a.index.search("hippocampus memory traces", top_k=5)
    assert len(res) == 1  # only one chunk matches: lexical leader is unambiguous
    a.ask("hippocampus memory traces")
    assert rr.calls == 0  # semantic model never invoked
    a.index.add([
        Chunk("alpha beta gamma delta epsilon zeta eta theta iota", "b.pdf", 3, 0, 0),
        Chunk("alpha beta gamma delta epsilon zeta eta theta iota", "b.pdf", 4, 0, 0),
    ])
    a.ask("alpha beta gamma")  # identical chunks: exact tie, rerank must fire
    assert rr.calls > 0
