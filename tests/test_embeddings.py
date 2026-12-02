import numpy as np

from rca.embeddings import KeywordEmbedder, make_embedder


def cosine(a, b):
    return float(a @ b)


def test_embeddings_are_normalized():
    emb = KeywordEmbedder()
    mat = emb.embed(["hello world", "مرحبا بالعالم", ""])
    norms = np.linalg.norm(mat, axis=1)
    assert abs(norms[0] - 1.0) < 1e-6
    assert abs(norms[1] - 1.0) < 1e-6
    assert norms[2] == 0.0  # empty text embeds to a zero vector, no NaN


def test_similar_texts_score_higher_than_dissimilar():
    emb = KeywordEmbedder()
    q, related, unrelated = emb.embed([
        "sleep and memory consolidation",
        "sleep improves memory consolidation during the night",
        "tractor maintenance and harvest schedules",
    ])
    assert cosine(q, related) > cosine(q, unrelated)
    assert cosine(q, related) > 0.1


def test_arabic_matching_works():
    emb = KeywordEmbedder()
    q, related, unrelated = emb.embed([
        "أثر النوم على الذاكرة",
        "النوم يساعد على ترسيخ الذاكرة",
        "صيانة الجرارات الزراعية",
    ])
    assert cosine(q, related) > cosine(q, unrelated)


def test_no_shared_terms_scores_near_zero():
    emb = KeywordEmbedder()
    q, other = emb.embed(["zzzz qqqq", "alpha beta"])
    assert abs(cosine(q, other)) < 0.05


def test_deterministic():
    emb = KeywordEmbedder()
    assert np.array_equal(emb.embed(["repeat me"]), emb.embed(["repeat me"]))


def test_make_embedder_offline_path_gives_no_notice():
    embedder, notice = make_embedder(prefer_ml=False)
    assert embedder.name == "keyword-v3"
    assert notice is None


def test_arabic_diacritics_and_alef_variants_match():
    from rca.embeddings import normalize_text
    assert normalize_text("الْعِلْمُ") == normalize_text("العلم")
    assert normalize_text("أحمد إبراهيم") == normalize_text("احمد ابراهيم")
    assert normalize_text("مصطفى") == normalize_text("مصطفي")


def test_undiacritized_query_finds_diacritized_passage():
    from rca.chunking import chunk_pages
    from rca.embeddings import KeywordEmbedder
    from rca.index import VectorIndex
    from rca.types import PageText
    pages = [
        PageText("a.pdf", 1, ["أَهَمِّيَّةُ الْعِلْمِ فِي بِنَاءِ الْحَضَارَةِ الإسلامية"]),
        PageText("b.pdf", 1, ["حصاد القمح وصيانة الجرارات الزراعية"]),
    ]
    idx = VectorIndex(KeywordEmbedder())
    idx.add(chunk_pages(pages, max_words=100))
    res = idx.search("العلم والحضارة الاسلامية", top_k=2)
    assert res and res[0][0].file == "a.pdf"


def test_persian_letter_forms_fold_to_arabic():
    from rca.embeddings import normalize_text
    assert normalize_text("كتاب") == normalize_text("کتاب")
    assert normalize_text("حياة") == normalize_text("حیاة")
    assert normalize_text("هذا") == normalize_text("ھذا")
