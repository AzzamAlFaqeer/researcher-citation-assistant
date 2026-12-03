"""Build an APA-style reference string from PDF metadata, with fallbacks.

PDF metadata is often empty, so the title falls back to the file name and
a missing year becomes 'n.d.' (APA convention for no date).
"""

import re
from pathlib import Path


def _year(metadata):
    raw = (metadata.get("creationDate") or metadata.get("modDate") or "")
    match = re.search(r"(\d{4})", raw)
    return match.group(1) if match else None


def display_title(metadata):
    """The document's real title from PDF metadata, or None when absent."""
    metadata = metadata or {}
    return (metadata.get("title") or "").strip() or None


def apa_reference(metadata, filename):
    """e.g. 'Smith, J. (2020). Deep work.' or 'Deep work. (n.d.).'"""
    metadata = metadata or {}
    title = (metadata.get("title") or "").strip()
    if not title:
        title = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    author = (metadata.get("author") or "").strip()
    year = _year(metadata) or "n.d."
    if author:
        return f"{author} ({year}). {title}."
    return f"{title}. ({year})."
