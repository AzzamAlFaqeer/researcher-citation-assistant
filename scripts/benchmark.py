"""Benchmark harness: build a hard corpus, measure the engine, print literal numbers.

  python scripts/benchmark.py make-corpus --out bench_output/corpus [--texts DIR]
  python scripts/benchmark.py run --corpus bench_output/corpus --engine keyword|st

Corpus:
  - real public-domain books (archive.org/Gutenberg texts, rendered to PDF
    with a recorded page map so page-level hit rate is measurable)
  - a synthetic 150-page Arabic book (template-generated, no external data)
  - noisy "scanned" PDFs (rendered pages + noise + rotation, image-only)

Metrics per engine: top-1/top-3 page hit rate on generated questions, junk
question rejection rate, index build time, query latency (avg/p95), peak
memory (ru_maxrss delta). Results go to bench_output/results-<engine>.json
plus a printed table.
"""

import argparse
import io
import json
import math
import random
import resource
import statistics
import sys
import textwrap
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pymupdf  # noqa: E402

from rca.chunking import normalize  # noqa: E402

BOOKS = [
    # name, language, url (public domain)
    ("pride_and_prejudice", "en",
     "https://archive.org/download/prideandprejudic01342gut/pandp12.txt"),
    ("moby_dick", "en",
     "https://archive.org/download/mobydickorthewha02701gut/mobydickorthewha02701gut_djvu.txt"),
    ("tale_of_two_cities", "en",
     "https://archive.org/download/taleoftwocities0000dick_k8h4/taleoftwocities0000dick_k8h4_djvu.txt"),
    ("candide_fr", "fr",
     "https://archive.org/download/romansvolume4can04650gut/candi10.txt"),
    ("faust_de", "de",
     "https://archive.org/download/faustdertragdi00goetuoft/faustdertragdi00goetuoft_djvu.txt"),
    # real Arabic: Les Prolégomènes d'Ibn Khaldoun, de Slane edition, Paris
    # 1858 (public domain), archive.org OCR text of the scan - noisy by nature
    ("muqaddima_ar", "ar",
     "https://archive.org/download/AAlexandrina-028220/028220_%D9%85%D9%82%D8%AF%D9%85%D8%A9_%D8%A7%D8%A8%D9%86_%D8%AE%D9%84%D8%AF%D9%88%D9%86_%3D_prol%C3%A9gom%C3%A8nes_d'Ebn_Kilaldoun_texte_arabe_djvu.txt"),
]

BOOK_META = {
    "pride_and_prejudice": ("Pride and Prejudice", "Austen, J.", "D:18130101000000"),
    "moby_dick": ("Moby Dick; or, The Whale", "Melville, H.", "D:18510101000000"),
    "tale_of_two_cities": ("A Tale of Two Cities", "Dickens, C.", "D:18590101000000"),
    "candide_fr": ("Candide, ou l'Optimisme", "Voltaire", "D:17590101000000"),
    "faust_de": ("Faust: Der Tragödie erster Teil", "Goethe, J. W.", "D:18080101000000"),
    "muqaddima_ar": ("مقدمة ابن خلدون", "ابن خلدون", "D:18580101000000"),
    "arabic_synthetic": ("موسوعة البحث التجريبية", "مولّد آلي", "D:20260101000000"),
}

FONT_PATH = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Amiri-Regular.ttf"

# ---------------------------------------------------------------- corpus ----


def _wrap_pages(text, width=88, lines_per_page=45):
    """Deterministic pagination: wrap paragraphs, fill fixed-height pages."""
    pages, lines = [], []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        wrapped = textwrap.wrap(para, width=width) or [""]
        for line in wrapped:
            lines.append(line)
            if len(lines) == lines_per_page:
                pages.append(lines)
                lines = []
    if lines:
        pages.append(lines)
    return pages


def _write_pdf(pages, out_path, name, arabic=False):
    doc = pymupdf.open()
    for lines in pages:
        page = doc.new_page()
        kwargs = {"fontsize": 11}
        if arabic:
            kwargs.update({"fontname": "amiri", "fontfile": str(FONT_PATH)})
        y = 56
        for line in lines:
            page.insert_text((56, y), line, **kwargs)
            y += 16
    title, author, created = BOOK_META[name]
    doc.set_metadata({"title": title, "author": author, "creationDate": created})
    doc.save(str(out_path), deflate=True)
    doc.close()


def _save_book(name, text, out_dir, arabic=False):
    pages = _wrap_pages(text)
    pdf_path = out_dir / f"{name}.pdf"
    _write_pdf(pages, pdf_path, name, arabic=arabic)
    sidecar = {"name": name, "pages": ["\n".join(p) for p in pages]}
    (out_dir / f"{name}.pages.json").write_text(
        json.dumps(sidecar, ensure_ascii=False), encoding="utf-8")
    return pdf_path, len(pages)


AR_TOPICS = [
    ("الفضاء والكواكب", ["كوكب", "مدار", "مجرة", "نجم", "قمر", "شمس"]),
    ("طب القلب", ["قلب", "شريان", "نبض", "دم", "صمام", "تشخيص"]),
    ("التاريخ العباسي", ["خليفة", "بغداد", "وزير", "دولة", "معركة", "عصر"]),
    ("الشعر الجاهلي", ["قصيدة", "معلقة", "بيت", "قافية", "وزن", "شاعر"]),
    ("الاقتصاد والتجارة", ["سوق", "تاجر", "عملة", "ربح", "سلعة", "طريق"]),
    ("جغرافيا الأنهار", ["نهر", "مصب", "وادي", "ماء", "سد", "فيضان"]),
    ("علم الجبر", ["معادلة", "مجهول", "كسر", "حد", "متغير", "خوارزم"]),
    ("فيزياء الضوء", ["ضوء", "عدسة", "انعكاس", "انكسار", "طيف", "موجة"]),
    ("كيمياء العناصر", ["عنصر", "ذرة", "تفاعل", "حمض", "مركب", "جدول"]),
    ("علم النحو", ["فاعل", "مفعول", "جملة", "إعراب", "حرف", "اسم"]),
]

AR_TEMPLATES = [
    "يعد {a} من أهم موضوعات {topic}، وقد درسه العلماء دراسة مستفيضة.",
    "تشير المصادر إلى أن {a} و{b} يرتبطان ارتباطاً وثيقاً في باب {topic}.",
    "من المسائل المشهورة في {topic}: مسألة {a} وأثرها على {b} و{c}.",
    "ذهب جمهور الباحثين إلى أن {a} أصل في فهم {topic}، وخالفهم قوم في {b}.",
    "وقد لخص ابن الأثير القول في {a} فقال: هو مفتاح {topic} وسبيل {b}.",
    "ومن فوائد هذا الباب أن {a} يعين على ضبط {b} وتصحيح {c} عند الطالب.",
]


AR_EXTRA = {
    "الفضاء والكواكب": ["مذنبات", "سدم", "كويكبات", "مسارات", "انفجارات", "إشعاعات", "تلسكوبات", "مجرات", "أقمار", "نيازك"],
    "طب القلب": ["شرايين", "أذينين", "بطينين", "تجلطات", "قسطرة", "تخطيط", "إيقاعات", "عضلات", "صمامات", "أوعية"],
    "التاريخ العباسي": ["خلفاء", "دواوين", "بربك", "أصقاع", "بيمارستان", "تراجمة", "فتوحات", "أموال", "رسائل", "حواضر"],
    "الشعر الجاهلي": ["معلقات", "قوافي", "أوزان", "بحور", "مجالس", "رواة", "مفردات", "نسيب", "رحيل", "وقوف"],
    "الاقتصاد والتجارة": ["قوافل", "أسواق", "عملات", "موانئ", "بضائع", "دفاتر", "مسارات", "أرباح", "شركات", "رسوم"],
    "جغرافيا الأنهار": ["روافد", "مصبات", "وديان", "سدود", "فيضانات", "جريان", "مناسيب", "تربة", "دلتا", "ينابيع"],
    "علم الجبر": ["معادلات", "مجهولات", "كسور", "مربعات", "جذور", "حدود", "متتابعات", "خوارزميات", "براهين", "مقادير"],
    "فيزياء الضوء": ["عدسات", "انعكاسات", "انكسارات", "أطياف", "موجات", "مناشير", "تداخل", "حيود", "سرعات", "أشعة"],
    "كيمياء العناصر": ["ذرات", "تفاعلات", "أحماض", "قواعد", "مركبات", "أكاسيد", "محاليل", "بلورات", "روابط", "شوارد"],
    "علم النحو": ["فواعل", "مفاعيل", "جمل", "إعرابات", "حروف", "أسماء", "أفعال", "تنوين", "خبر", "مبتدأ"],
}

AR_RARE_TEMPLATE = " ومن مفردات هذا الموضع تحديداً: {r1} و{r2}."

# digit -> Arabic letter, for coining per-paragraph unique marker words out of
# pure letters (digits could be re-ordered by the visual-order extraction path)
_AR_DIGIT_LETTERS = "ابتثجحخدذر"


def _marker(serial):
    """Unique pure-letter marker word for one paragraph, e.g. علامةبتث."""
    code = "".join(_AR_DIGIT_LETTERS[int(d)] for d in str(serial))
    return "علامة" + code


def generate_arabic_book(paras_per_topic=300, seed=7):
    """~130 synthetic Arabic pages: 10 topics, template-generated sentences.

    Every paragraph carries two rare words sampled per topic plus a unique
    coined marker word (علامة + letter-coded serial), so pages are
    distinguishable and page-level hit rate is measurable (round-2 corpus
    repeated six keywords per topic, which made pages near-identical).
    """
    rnd = random.Random(seed)
    chapters = []
    serial = 0
    for topic, words in AR_TOPICS:
        extra = AR_EXTRA[topic]
        paras = []
        for _ in range(paras_per_topic):
            a, b, c = rnd.sample(words, 3)
            r1, r2 = rnd.sample(extra, 2)
            para = rnd.choice(AR_TEMPLATES).format(a=a, b=b, c=c, topic=topic)
            if rnd.random() < 0.7:
                para = para + AR_RARE_TEMPLATE.format(r1=r1, r2=r2)
            para = para + " " + _marker(serial) + "."
            serial += 1
            paras.append(para)
        chapters.append("\n".join(paras))
    return "\n".join(chapters)


def _download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "bench/1.0"})
    with urllib.request.urlopen(req, timeout=120) as res:
        dest.write_bytes(res.read())


def make_noisy_scan(src_pdf, out_pdf, pages_range, dpi=150, seed=3):
    """Render pages to noisy rotated images and rebuild an image-only PDF."""
    from PIL import Image, ImageFilter

    rnd = random.Random(seed)
    src = pymupdf.open(str(src_pdf))
    out = pymupdf.open()
    for pno in pages_range:
        pix = src[pno].get_pixmap(dpi=dpi)
        img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
        img = img.rotate(rnd.uniform(-1.6, 1.6), expand=True, fillcolor=255)
        # speckle noise
        px = img.load()
        for _ in range(img.width * img.height // 220):
            x, y = rnd.randrange(img.width), rnd.randrange(img.height)
            px[x, y] = rnd.randrange(120)
        img = img.filter(ImageFilter.GaussianBlur(0.4))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        page = out.new_page(width=img.width, height=img.height)
        page.insert_image(page.rect, stream=buf.getvalue())
    title, author, created = BOOK_META["arabic_synthetic"]
    out.set_metadata({"title": "scanned subset", "author": author, "creationDate": created})
    out.save(str(out_pdf), deflate=True)
    out.close()
    src.close()


def cmd_make_corpus(args):
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    texts_dir = Path(args.texts) if args.texts else out_dir / "texts"
    texts_dir.mkdir(exist_ok=True)
    manifest = []

    for name, lang, url in BOOKS:
        txt = texts_dir / f"{name}.txt"
        if not txt.exists():
            print(f"downloading {name} ...")
            _download(url, txt)
        text = txt.read_text(encoding="utf-8", errors="replace")
        # skip Gutenberg headers/footers crudely: keep the middle 90%
        lines = text.split("\n")
        text = "\n".join(lines[len(lines) // 20: -len(lines) // 20 or None])
        pdf, n = _save_book(name, text, out_dir, arabic=(lang == "ar"))
        manifest.append({"name": name, "lang": lang, "pages": n})
        print(f"{name}: {n} pages -> {pdf.name}")

    arabic = generate_arabic_book()
    pdf, n = _save_book("arabic_synthetic", arabic, out_dir, arabic=True)
    manifest.append({"name": "arabic_synthetic", "lang": "ar", "pages": n})
    print(f"arabic_synthetic: {n} pages -> {pdf.name}")

    _make_scans(out_dir, manifest)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("manifest written:", out_dir / "manifest.json")


def make_shaped_arabic_pdf(pages_text, out_pdf):
    """Render Arabic pages as PROPERLY SHAPED text (visual quality only).

    Used as the scan source: insert_text leaves Arabic unshaped and reversed,
    which tesseract cannot read. insert_htmlbox shapes correctly; its text
    layer does not round-trip, but a scan only needs pixels.
    """
    doc = pymupdf.open()
    arch = pymupdf.Archive(str(FONT_PATH.parent))
    style = ("<style>@font-face {font-family: amiri; src: url(%s);}</style>"
             % FONT_PATH.name)
    for text in pages_text:
        page = doc.new_page()
        body = "".join(
            '<div dir="rtl" style="font-family:amiri; font-size:11px; '
            'line-height:1.5">%s</div>' % line.replace("&", "&amp;").replace("<", "&lt;")
            for line in text.split(chr(10)) if line.strip())
        spare = page.insert_htmlbox(
            pymupdf.Rect(40, 40, 555, 800), style + body, archive=arch)
        if spare[1] < 1.0:
            print(f"warning: shaped arabic page scaled to {spare[1]:.2f}")
    doc.save(str(out_pdf), deflate=True)
    doc.close()


def _make_scans(out_dir, manifest):
    # noisy scans: 30 pages of the first English book + 12 Arabic pages
    en_pdf = out_dir / "pride_and_prejudice.pdf"
    make_noisy_scan(en_pdf, out_dir / "scan_en_noisy.pdf", range(10, 40))
    ar_pdf = out_dir / "arabic_synthetic.pdf"
    ar_pages = json.loads((out_dir / "arabic_synthetic.pages.json")
                          .read_text(encoding="utf-8"))["pages"]
    shaped_src = out_dir / "_scan_ar_src.pdf"
    make_shaped_arabic_pdf(ar_pages[5:17], shaped_src)
    make_noisy_scan(shaped_src, out_dir / "scan_ar_noisy.pdf", range(12))
    shaped_src.unlink()
    manifest.append({"name": "scan_en_noisy", "lang": "en", "pages": 30, "scan": True,
                     "source": "pride_and_prejudice", "first_page": 11})
    manifest.append({"name": "scan_ar_noisy", "lang": "ar", "pages": 12, "scan": True,
                     "source": "arabic_synthetic", "first_page": 6})


# ------------------------------------------------------------- benchmark ----

STOP = set("the a an and of to in is was were are be been it its as at by for on with that this from or not have has had he she his her they their them we our you your i do does did will would can could shall should may might must de la le les des du un une et en dans qui que au aux ce cette pour par sur avec pas ne son sa ses il elle nous vous on je tu mais ou donc or ni car der die das den dem des ein eine und in zu von mit auf für ist sind war waren es sich an bei aus nach wie auch oder aber nicht so vom zum zur im am".split())


def make_questions(pages, n, lang, seed=11):
    """Pick pages, build a question from distinctive words; gold = page no.

    Distinctive = lowest document frequency across the book's pages, so the
    question keys on words that identify the page instead of boilerplate that
    appears everywhere (round-3: Arabic template words swamped the rare ones).
    """
    rnd = random.Random(seed)
    picks = rnd.sample(range(len(pages)), min(n, len(pages)))

    def content_words(line):
        words = [w.strip(".,;:!?()[]\"'«»—-").lower() for w in line.split()]
        return [w for w in words if len(w) > 4 and w not in STOP]

    df = {}
    for page in pages:
        seen = set()
        for ln in page.split("\n"):
            seen.update(content_words(ln))
        for w in seen:
            df[w] = df.get(w, 0) + 1

    questions = []
    for idx in picks:
        raw = [ln for ln in pages[idx].split("\n")]
        lines = [ln for ln in raw if len(ln.split()) >= 6]
        if len(lines) < 3 or max((len(set(content_words(ln))) for ln in lines), default=0) < 3:
            # poetry / short-line pages: join adjacent lines into units so a
            # question can be formed at all (faust_de yielded 1 question in
            # round 2 because verse lines fail the 6-word filter)
            units = [" ".join(raw[i:i + k]) for k in (2, 3)
                     for i in range(len(raw) - k + 1)]
            lines = lines + [u for u in units if len(u.split()) >= 6]
        if not lines:
            continue
        # prefer lines carrying page-identifying words (lowest document
        # frequency); a line made only of shared boilerplate has no single
        # correct page, so it is a bad benchmark question, not an engine miss
        rnd.shuffle(lines)
        line = min(lines, key=lambda ln: (
            min([df.get(w, 0) for w in content_words(ln)] or [10**9]),
            -len(set(content_words(ln)))))
        content = sorted(set(content_words(line)), key=lambda w: df.get(w, 0))[:6]
        if len(content) < 2:
            continue
        questions.append({"question": " ".join(content), "page": idx + 1})
    return questions


JUNK = ["qxzj kjwvh blorp znq", "wvqzf jxk plmk rdts", "qzxwvj klmnp bhfdg"]


def _paraphrase_questions(corpus, entry):
    """Resolve handcrafted paraphrase questions for one document.

    Each fixture carries a verbatim anchor; the gold page is the page that
    contains the anchor, resolved against the recorded page map.
    """
    fixture = Path(__file__).with_name("paraphrase_questions.json")
    entries = json.loads(fixture.read_text(encoding="utf-8"))
    sidecar = corpus / f"{entry['name']}.pages.json"
    if not sidecar.exists():
        return []
    pages = json.loads(sidecar.read_text(encoding="utf-8"))["pages"]
    flat = [" ".join(p.lower().split()) for p in pages]
    questions = []
    for item in entries:
        if item["book"] != entry["name"]:
            continue
        anchor = " ".join(item["anchor"].lower().split())
        anchor_pages = [i + 1 for i, p in enumerate(flat) if anchor in p]
        if anchor_pages:
            questions.append({"question": item["question"], "page": anchor_pages[0]})
    return questions


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def cmd_run(args):
    from rca import Assistant, NoRelevantPassagesError  # noqa
    from rca.embeddings import KeywordEmbedder, STEmbedder

    corpus = Path(args.corpus)
    manifest = json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    if args.only:
        manifest = [m for m in manifest if m["name"] in args.only.split(",")]
    if args.skip_scans:
        manifest = [m for m in manifest if not m.get("scan")]

    if args.engine == "hybrid":
        embedder = KeywordEmbedder()
        assistant = Assistant(embedder=embedder, reranker=STEmbedder())
    elif args.engine == "st":
        embedder = STEmbedder()
        assistant = Assistant(embedder=embedder)
    else:
        embedder = KeywordEmbedder()
        assistant = Assistant(embedder=embedder)
    engine_label = args.engine

    base_mem = rss_mb()
    results = {"engine": engine_label, "docs": [], "totals": {}}
    q_per_doc = args.questions

    t_build_start = time.perf_counter()
    for entry in manifest:
        name = entry["name"]
        pdf = corpus / f"{name}.pdf"
        t0 = time.perf_counter()
        report = assistant.add_document(pdf)
        build_s = time.perf_counter() - t0
        doc_res = {"name": name, "lang": entry["lang"], "pages": report.pages,
                   "chunks": report.chunks, "ocr_pages": report.ocr_pages,
                   "build_s": round(build_s, 2)}

        if args.paraphrase:
            questions = _paraphrase_questions(corpus, entry)
        elif entry.get("scan"):
            # gold for scans: question from the source book's mapped page
            src_pages = json.loads(
                (corpus / f"{entry['source']}.pages.json").read_text(encoding="utf-8"))["pages"]
            first = entry["first_page"]
            # questions come only from the source pages this scan contains,
            # so gold = position inside the scan
            window = src_pages[first - 1:first - 1 + entry["pages"]]
            questions = make_questions(window, q_per_doc, entry["lang"], seed=first)
        else:
            pages = json.loads(
                (corpus / f"{name}.pages.json").read_text(encoding="utf-8"))["pages"]
            questions = make_questions(pages, q_per_doc, entry["lang"])

        hits1 = hits3 = 0
        lat = []
        asked = 0
        for q in questions:
            asked += 1
            t1 = time.perf_counter()
            try:
                ans = assistant.ask(q["question"], top_k=3)
            except NoRelevantPassagesError:
                lat.append(time.perf_counter() - t1)
                continue
            lat.append(time.perf_counter() - t1)
            got = [qt.page for qt in ans.quotes]
            if got and got[0] == q["page"]:
                hits1 += 1
            if q["page"] in got:
                hits3 += 1
        doc_res.update({
            "questions": asked, "top1": hits1, "top3": hits3,
            "top1_rate": round(hits1 / max(asked, 1), 3),
            "top3_rate": round(hits3 / max(asked, 1), 3),
            "query_avg_ms": round(statistics.mean(lat) * 1000, 1) if lat else None,
            "query_p95_ms": round(sorted(lat)[max(0, math.ceil(0.95 * len(lat)) - 1)] * 1000, 1) if lat else None,
        })
        results["docs"].append(doc_res)
        print(f"{name}: top1 {hits1}/{asked} top3 {hits3}/{asked} "
              f"build {build_s:.1f}s avg {doc_res['query_avg_ms']}ms")

    results["totals"]["build_total_s"] = round(time.perf_counter() - t_build_start, 2)

    junk_rejected = 0
    for junk in JUNK:
        try:
            assistant.ask(junk)
        except NoRelevantPassagesError:
            junk_rejected += 1
    results["totals"]["junk_rejected"] = f"{junk_rejected}/{len(JUNK)}"
    results["totals"]["peak_mem_mb"] = round(rss_mb(), 1)
    results["totals"]["mem_delta_mb"] = round(rss_mb() - base_mem, 1)
    results["totals"]["questions"] = sum(d["questions"] for d in results["docs"])
    results["totals"]["top1_rate"] = round(
        sum(d["top1"] for d in results["docs"]) / max(results["totals"]["questions"], 1), 3)
    results["totals"]["top3_rate"] = round(
        sum(d["top3"] for d in results["docs"]) / max(results["totals"]["questions"], 1), 3)

    out = Path(args.out or corpus / f"results-{args.engine}.json")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(results["totals"], ensure_ascii=False, indent=2))
    print("results written:", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    mc = sub.add_parser("make-corpus")
    mc.add_argument("--out", required=True)
    mc.add_argument("--texts", help="dir with pre-downloaded <name>.txt files")
    mc.set_defaults(func=cmd_make_corpus)
    rn = sub.add_parser("run")
    rn.add_argument("--corpus", required=True)
    rn.add_argument("--engine", choices=["keyword", "st", "hybrid"], default="keyword")
    rn.add_argument("--questions", type=int, default=8)
    rn.add_argument("--only", help="comma-separated doc names")
    rn.add_argument("--skip-scans", action="store_true")
    rn.add_argument("--paraphrase", action="store_true",
                    help="ask the handcrafted paraphrase questions instead of generated ones")
    rn.add_argument("--out")
    rn.set_defaults(func=cmd_run)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
