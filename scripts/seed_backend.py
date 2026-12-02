"""Upload the synthetic sample PDF to a running API so UI tests have data.

Usage: python scripts/seed_backend.py [http://127.0.0.1:8000]
"""
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from rca.sample import create_sample_pdf  # noqa: E402


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "sample.pdf"
        create_sample_pdf(pdf)
        with httpx.Client(base_url=base, timeout=60) as c:
            r = c.post("/documents/jobs", files={"file": ("sample.pdf", pdf.read_bytes(), "application/pdf")})
            r.raise_for_status()
            job = r.json()["job_id"]
            for _ in range(120):
                st = c.get(f"/documents/jobs/{job}").json()
                if st.get("status") in ("done", "completed", "finished", "ready"):
                    print("seeded:", st)
                    return
                if st.get("status") in ("error", "failed"):
                    sys.exit(f"seed failed: {st}")
                time.sleep(1)
            sys.exit("seed timed out")


if __name__ == "__main__":
    main()
