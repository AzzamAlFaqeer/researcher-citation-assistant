"""Space entry point: the normal API plus a synthetic sample PDF loaded at
startup when the library is empty (free Spaces have a temporary disk, so a
restart would otherwise leave the demo empty). Sample data only."""
import tempfile
import threading
from pathlib import Path

from rca.api import Library, create_app
from rca.sample import create_sample_pdf

lib = Library()
# Public demo: sample only. Uploads and deletes are refused by the backend
# itself (HTTP 403), not just hidden in the UI.
app = create_app(lib, read_only=True)


def _seed():
    try:
        if lib.documents():
            return
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "sample.pdf"
            create_sample_pdf(pdf)
            lib.add_pdf("sample.pdf", pdf.read_bytes())
    except Exception as exc:  # never block startup
        print("sample seed skipped:", exc)


threading.Thread(target=_seed, daemon=True).start()
