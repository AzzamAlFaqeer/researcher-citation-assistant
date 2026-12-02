from rca.chunking import chunk_pages
from rca.embeddings import KeywordEmbedder
from rca.index import VectorIndex
from rca.types import PageText


def build_index():
    pages = [
        PageText("a.pdf", 1, ["sleep and memory consolidation at night"]),
        PageText("b.pdf", 1, ["tractor maintenance and harvest schedules"]),
    ]
    idx = VectorIndex(KeywordEmbedder())
    idx.add(chunk_pages(pages, max_words=100))
    return idx


def test_search_returns_best_chunk_first():
    idx = build_index()
    results = idx.search("how does sleep affect memory", top_k=2)
    assert results
    assert results[0][0].file == "a.pdf"
    assert results[0][1] > 0


def test_min_score_filters_unrelated():
    idx = build_index()
    weak = idx.search("zzzz qqqq vvvv", min_score=0.0)
    # signed hashing keeps unrelated scores near zero (never above 0.05)
    assert all(score < 0.05 for _chunk, score in weak)
    assert idx.search("zzzz qqqq vvvv", min_score=0.05) == []


def test_empty_index_returns_nothing():
    idx = VectorIndex(KeywordEmbedder())
    assert idx.search("anything") == []


def test_save_load_round_trip(tmp_path):
    idx = build_index()
    path = tmp_path / "index.pkl"
    idx.save(path)
    loaded = VectorIndex.load(path, KeywordEmbedder())
    assert len(loaded) == len(idx)
    assert loaded.search("sleep memory")[0][0].file == "a.pdf"


def test_load_rejects_wrong_embedder(tmp_path):
    idx = build_index()
    path = tmp_path / "index.pkl"
    idx.save(path)

    class Other:
        name = "other"

        def embed(self, texts):  # pragma: no cover - never reached
            raise AssertionError

    try:
        VectorIndex.load(path, Other())
    except ValueError as err:
        assert "keyword-v3" in str(err)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")


def _lexical_index():
    from rca.index import LexicalIndex
    pages = [
        PageText("a.pdf", 1, ["sleep and memory consolidation at night"]),
        PageText("b.pdf", 1, ["tractor maintenance and harvest schedules"]),
    ]
    idx = LexicalIndex(KeywordEmbedder())
    idx.add(chunk_pages(pages, max_words=100))
    return idx


def test_lexical_search_best_first():
    idx = _lexical_index()
    results = idx.search("how does sleep affect memory", top_k=2)
    assert results and results[0][0].file == "a.pdf"


def test_lexical_exact_zero_for_no_overlap():
    idx = _lexical_index()
    assert idx.search("zzzz qqqq vvvv", min_score=0.0) == []


def test_lexical_save_load_round_trip(tmp_path):
    idx = _lexical_index()
    path = tmp_path / "lex.pkl"
    idx.save(path)
    from rca.index import LexicalIndex
    loaded = LexicalIndex.load(path, KeywordEmbedder())
    assert len(loaded) == 2
    assert loaded.search("sleep memory")[0][0].file == "a.pdf"
