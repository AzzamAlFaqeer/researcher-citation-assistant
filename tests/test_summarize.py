from rca.pipeline import Quote
from rca.summarize import extractive_explanation


def make_quote(text, page=1):
    return Quote(text=text, file="f.pdf", page=page, para_start=1,
                 para_end=1, score=1.0, method="text")


def test_distinctive_words_beat_common_words():
    q1 = make_quote(
        "Photosynthesis converts light into chemical energy in chloroplasts. "
        "This process sustains nearly all plant life on earth.")
    q2 = make_quote(
        "Sleep matters for health and memory and learning and life. "
        "People sleep every night in most cultures around the world.")
    out = extractive_explanation("photosynthesis chloroplasts sleep", [q1, q2])
    # 'photosynthesis' and 'chloroplasts' are rare in the quote set; their
    # sentence must be picked even though q2 shares more raw words
    assert "Photosynthesis converts light" in out


def test_at_most_one_sentence_per_quote_and_source_order():
    q1 = make_quote(
        "Alpha first fact about sleep consolidation. "
        "Beta second fact about sleep consolidation.")
    q2 = make_quote("Gamma fact about sleep consolidation elsewhere.")
    out = extractive_explanation("sleep consolidation", [q1, q2])
    assert out.count("Alpha") + out.count("Beta") <= 1, out
    # sentences appear in quote order: q1's sentence before q2's
    if "Gamma" in out and ("Alpha" in out or "Beta" in out):
        first = out.find("Alpha") if "Alpha" in out else out.find("Beta")
        assert first < out.find("Gamma"), out


def test_explanation_never_invents_text():
    q1 = make_quote("The hippocampus replays experiences during sleep.")
    out = extractive_explanation("hippocampus sleep", [q1])
    assert out in q1.text
