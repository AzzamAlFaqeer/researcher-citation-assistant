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
