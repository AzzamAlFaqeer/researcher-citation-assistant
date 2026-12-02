from rca.chunking import chunk_pages, normalize, split_paragraphs, word_count
from rca.types import PageText


def make_page(paragraphs, page=1):
    return PageText(file="book.pdf", page=page, paragraphs=paragraphs)


def test_split_paragraphs_on_blank_lines():
    text = "First para.\nline two.\n\nSecond para.\n\n\nThird para."
    assert split_paragraphs(text) == [
        "First para. line two.",
        "Second para.",
        "Third para.",
    ]


def test_normalize_collapses_whitespace():
    assert normalize("a\n  b\t\tc") == "a b c"


def test_chunks_keep_citation_metadata():
    paras = [f"Paragraph {i} about topic {i}." for i in range(6)]
    pages = [make_page(paras[:3], page=1), make_page(paras[3:], page=2)]
    chunks = chunk_pages(pages, max_words=8, overlap_words=2)
    assert chunks
    for chunk in chunks:
        assert chunk.file == "book.pdf"
        assert chunk.page in (1, 2)
        assert 0 <= chunk.para_start <= chunk.para_end
        # chunk text contains its own paragraphs
        for idx in range(chunk.para_start, chunk.para_end + 1):
            src = paras[idx] if chunk.page == 1 else paras[3:][idx]
            assert src in chunk.text


def test_overlap_carries_words_between_chunks():
    paras = [
        "alpha bravo charlie delta echo",
        "foxtrot golf hotel india juliet",
        "kilo lima mike november oscar",
        "papa quebec romeo sierra tango",
    ]
    chunks = chunk_pages([make_page(paras)], max_words=10, overlap_words=4)
    assert len(chunks) >= 2
    first_words = set(chunks[0].text.split())
    second_words = set(chunks[1].text.split())
    assert first_words & second_words, "consecutive chunks should share overlap words"


def test_long_paragraph_kept_whole():
    long_para = " ".join(["word"] * 600)
    chunks = chunk_pages([make_page([long_para])], max_words=350)
    assert len(chunks) == 1
    assert chunks[0].text == long_para


def test_arabic_text_chunks_and_counts():
    paras = [
        "النوم ضروري لترسيخ الذاكرة عند الإنسان ويحسن الاستدلال.",
        "التغذية السليمة تدعم التركيز والانتباه أثناء المذاكرة الطويلة.",
    ]
    pages = [make_page(paras)]
    chunks = chunk_pages(pages, max_words=5, overlap_words=1)
    assert len(chunks) == 2
    assert word_count(paras[0]) == 8
    assert chunks[0].text == paras[0]
    assert chunks[1].text == paras[1]


def test_empty_pages_produce_no_chunks():
    pages = [PageText(file="blank.pdf", page=1, paragraphs=[])]
    assert chunk_pages(pages) == []
