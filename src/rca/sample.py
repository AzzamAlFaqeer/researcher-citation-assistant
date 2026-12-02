"""Generate a small synthetic multi-page sample PDF for demos and tests.

Purely synthetic text (no external data needed). An Arabic page is added
when the bundled Amiri font is available, so the demo covers bilingual
indexing and search end to end.
"""

from pathlib import Path

import pymupdf

FONT_PATH = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "Amiri-Regular.ttf"

EN_PAGES = [
    [
        "Sleep plays a central role in memory consolidation. During slow-wave "
        "sleep, the hippocampus replays newly encoded experiences, and these "
        "reactivations drive the gradual transfer of memories to neocortical "
        "networks where they become stable long-term representations.",
        "Experiments show that a night of sleep after learning improves recall "
        "more than an equal period of wakefulness, and that depriving "
        "participants of sleep selectively impairs the consolidation of "
        "declarative memories such as word lists and facts.",
    ],
    [
        "Nutrition shapes cognitive performance across the lifespan. Diets rich "
        "in omega-3 fatty acids, flavonoids, and whole grains are associated "
        "with better attention and slower cognitive decline in older adults.",
        "Glucose availability also matters for demanding mental work. Stable "
        "blood sugar supports sustained attention, while sharp spikes and "
        "crashes are linked to lapses in concentration during long tasks.",
    ],
    [
        "Climate variability affects agricultural yields through temperature "
        "extremes and shifting rainfall. Heat waves during flowering can "
        "reduce grain set, while erratic rain complicates planting decisions "
        "for smallholder farmers.",
        "Adaptation strategies include drought-tolerant crop varieties, "
        "adjusted sowing dates, and water harvesting. Their effectiveness "
        "depends on local soils, markets, and access to seasonal forecasts.",
    ],
    [
        "Taking notes by hand appears to support learning differently from "
        "typing. Because handwriting is slower, students tend to summarize and "
        "reframe ideas, which encourages deeper processing of the material.",
        "Typed notes, in contrast, are often near-verbatim transcripts. They "
        "capture more words but predict shallower understanding unless "
        "students review and reorganize them after the lecture.",
    ],
]

AR_PAGE = [
    "تؤدي الترجمة دوراً محورياً في نقل المعرفة بين الحضارات، فقد نقلت حركة "
    "الترجمة في العصر العباسي أعمال الفلسفة والطب والفلك من اليونانية والسريانية "
    "إلى العربية، وأضاف إليها العلماء العرب شروحاً وتعليقات أصبحت مراجع أساسية.",
    "يرى الباحثون أن جودة الترجمة لا تقاس بالحرفية، بل بقدرتها على نقل المعنى "
    "والسياق الثقافي، ولذلك تعد الترجمة التفسيرية ضرورية عند التعامل مع النصوص "
    "العلمية والفلسفية ذات المصطلحات الدقيقة.",
]

METADATA = {
    "title": "Sample Research Collection",
    "author": "R. Searcher",
    "creationDate": "D:20240315000000",
    "producer": "researcher-citation-assistant",
}


def create_sample_pdf(path, include_arabic=None, metadata=None):
    """Write the sample PDF. Returns True if an Arabic page was included."""
    if include_arabic is None:
        include_arabic = FONT_PATH.exists()
    doc = pymupdf.open()
    pages = [list(paras) for paras in EN_PAGES]
    if include_arabic:
        pages.append(list(AR_PAGE))
    for i, paragraphs in enumerate(pages):
        page = doc.new_page()
        use_arabic = include_arabic and i == len(pages) - 1
        rect = pymupdf.Rect(72, 72, page.rect.width - 72, page.rect.height - 72)
        text = "\n\n".join(paragraphs)
        kwargs = {"fontsize": 12, "align": 0}
        if use_arabic:
            kwargs.update({"fontname": "amiri", "fontfile": str(FONT_PATH)})
        leftover = page.insert_textbox(rect, text, **kwargs)
        if leftover < 0:
            raise RuntimeError("sample text did not fit on the page")
    doc.set_metadata(metadata or METADATA)
    doc.save(str(path))
    doc.close()
    return include_arabic
