"""Command line interface.

  python -m rca.cli demo                       # build a sample PDF, index it, answer a question
  python -m rca.cli ask FILE.pdf "question"    # index real files and ask
"""

import argparse
import sys
import tempfile
from pathlib import Path

from .errors import RCAError
from .pipeline import Assistant
from .sample import create_sample_pdf


def _print_answer(ans):
    print("\n=== الاقتباسات / Quotes ===")
    for q in ans.quotes:
        print(f"\n[{q.file}, صفحة/page {q.page}, فقرة/paragraph {q.paragraph_label}] "
              f"(score {q.score:.3f}, {q.method})")
        print(q.text)
    if ans.explanation:
        ar, en = ans.explanation_label
        print(f"\n=== {ar} / {en} ===")
        print(ans.explanation)
    if ans.references:
        print("\n=== المراجع / References (APA) ===")
        for ref in ans.references:
            print("- " + ref)
    for ar, en in ans.notices:
        print(f"\nتنبيه/Notice: {ar}\n{en}")


def _cmd_demo(args):
    out_dir = Path(args.dir) if args.dir else Path(tempfile.mkdtemp(prefix="rca-demo-"))
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf = out_dir / "sample_research.pdf"
    arabic = create_sample_pdf(pdf)
    print(f"Sample PDF written to {pdf} (Arabic page: {'yes' if arabic else 'no'})")
    assistant = Assistant(prefer_ml=False)  # offline keyword engine: no downloads in CI
    report = assistant.add_document(pdf)
    print(f"Indexed {report.file}: {report.pages} pages, {report.chunks} chunks "
          f"(OCR pages: {report.ocr_pages})")
    questions = ["How does sleep affect memory consolidation?"]
    if arabic:
        questions.append("دور الترجمة في نقل المعرفة بين الحضارات")
    for question in questions:
        print(f"\nQ: {question}")
        _print_answer(assistant.ask(question))
    return 0


def _cmd_ask(args):
    assistant = Assistant()
    for file in args.files:
        report = assistant.add_document(file)
        print(f"Indexed {report.file}: {report.pages} pages, {report.chunks} chunks "
              f"(OCR pages: {report.ocr_pages})")
    _print_answer(assistant.ask(args.question))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="rca", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="build a synthetic sample PDF and query it")
    demo.add_argument("--dir", help="output directory for the sample PDF")
    demo.set_defaults(func=_cmd_demo)
    ask = sub.add_parser("ask", help="index PDF files and ask a question")
    ask.add_argument("files", nargs="+", help="PDF files to index")
    ask.add_argument("question", help="research question")
    ask.set_defaults(func=_cmd_ask)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except RCAError as err:
        print(err.user_message("ar"), file=sys.stderr)
        print(err.user_message("en"), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
