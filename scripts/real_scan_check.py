#!/usr/bin/env python3
"""Real-scan check: retrieval on a genuine scanned Arabic book.

Inputs (public domain, archive.org item AAlexandrina-028220, Ibn Khaldun,
Prolegomenes, de Slane edition, Paris 1858):
  scan_real.pdf   image-only scan (421 pages)
  scan_text.pdf   archive.org's own OCR text layer, page-aligned, stored in
                  visual order (each word's letters reversed)

The engine OCRs the scan pages itself with Tesseract. Gold comes from the
archive.org text layer (a different OCR engine): questions are the rarest
words of a page in that layer, and a hit means the engine's OCR of the
scan retrieves that page. Two independent OCR systems have to agree on
the rare words, so this measures robustness to real OCR noise.

  python scripts/real_scan_check.py --scan scan_real.pdf --text scan_text.pdf \
      --pages 25 --start 40 --step 4
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pymupdf  # noqa: E402

from rca import Assistant, NoRelevantPassagesError  # noqa: E402
from rca.embeddings import normalize_text  # noqa: E402

TOKEN = re.compile(r"[\u0621-\u064a]+")  # input is already normalized


def gold_tokens(text):
    """Logical-order Arabic words from a visual-order text layer."""
    return [t[::-1] for t in TOKEN.findall(normalize_text(text)) if len(t) > 3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--pages", type=int, default=25)
    ap.add_argument("--start", type=int, default=40)
    ap.add_argument("--step", type=int, default=4)
    ap.add_argument("--words", type=int, default=5)
    ap.add_argument("--sample", type=int, default=0,
                    help="ask questions for only N evenly spaced pages")
    ap.add_argument("--save", help="save the built index here (pickle)")
    ap.add_argument("--out", default="/tmp/real_scan_sub.pdf")
    args = ap.parse_args()

    scan, txt = pymupdf.open(args.scan), pymupdf.open(args.text)
    picks = [args.start + i * args.step for i in range(args.pages)]
    sub = pymupdf.open()
    for p in picks:
        sub.insert_pdf(scan, from_page=p, to_page=p)
    sub.set_metadata({"title": "Prolegomenes d'Ibn Khaldoun (scan subset)",
                      "author": "Ibn Khaldun", "creationDate": "D:18580101000000"})
    sub.save(args.out, deflate=True)

    toks = [gold_tokens(txt[p].get_text()) for p in picks]
    df = {}
    for ts in toks:
        for w in set(ts):
            df[w] = df.get(w, 0) + 1
    questions = []
    keep = None
    if args.sample:
        keep = {int(i * len(picks) / args.sample) for i in range(args.sample)}
    for i, ts in enumerate(toks):
        if keep is not None and i not in keep:
            continue
        rare = sorted(set(ts), key=lambda w: (df[w], -len(w)))[: args.words]
        if len(rare) >= 3 and df[rare[0]] == 1:
            questions.append({"page": i + 1, "question": " ".join(rare)})

    assistant = Assistant(prefer_ml=False)
    t0 = time.time()
    report = assistant.add_document(args.out)
    build = time.time() - t0
    if args.save:
        assistant.index.save(args.save)
    h1 = h3 = refused = 0
    rows = []
    for q in questions:
        try:
            got = [x.page for x in assistant.ask(q["question"], top_k=3).quotes]
        except NoRelevantPassagesError:
            got = []
            refused += 1
        h1 += bool(got and got[0] == q["page"])
        h3 += q["page"] in got
        rows.append({**q, "got": got})
    result = {"pages": report.pages, "ocr_pages": report.ocr_pages,
              "build_s": round(build, 1), "questions": len(questions),
              "top1": h1, "top3": h3, "refused": refused}
    print(json.dumps(result, ensure_ascii=False))
    for r in rows:
        print(r["page"], r["got"], r["question"])


if __name__ == "__main__":
    main()
