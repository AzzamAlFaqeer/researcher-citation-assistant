#!/usr/bin/env python3
"""Regenerate the sample PDF: python scripts/make_sample.py [out.pdf]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rca.sample import create_sample_pdf  # noqa: E402

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample_research.pdf")
arabic = create_sample_pdf(out)
print(f"wrote {out} (Arabic page: {'yes' if arabic else 'no'})")
