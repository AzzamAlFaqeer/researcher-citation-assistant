"""Recover logical Arabic from visual-order presentation forms.

Some PDF generators (including several report and typesetting tools) write
Arabic as shaped glyphs in visual order. Extraction then yields Arabic
Presentation Forms (U+FB50-U+FEFF) with characters reversed per line,
which no search can match. This module detects that case and recovers the
logical text: NFKC maps the presentation forms back to standard letters,
and reversing a line that is overwhelmingly Arabic restores reading order.

Heuristic by design: lines mixing Arabic with lots of Latin/digits get
only the codepoint fix (order left as-is), because a correct mixed fix
needs the full bidi algorithm. Lines without presentation forms are
returned untouched.
"""

import re
import unicodedata

_PRESENTATION = re.compile(r"[\uFB50-\uFEFF]")
_ARABIC_CHAR = re.compile(r"[\u0600-\u06FF\uFB50-\uFEFF]")
_WORD = re.compile(r"\w+", re.UNICODE)


def fix_arabic_visual_text(text):
    """Fix one string (may contain newlines); line-by-line inside."""
    if not _PRESENTATION.search(text):
        return text
    return "\n".join(_fix_line(line) for line in text.split("\n"))


def _fix_line(line):
    if not _PRESENTATION.search(line):
        return line
    normalized = unicodedata.normalize("NFKC", line)
    words = _WORD.findall(normalized)
    if not words:
        return normalized
    arabic_words = sum(1 for w in words if _ARABIC_CHAR.match(w[0]))
    if arabic_words / len(words) < 0.8:
        return normalized  # mixed script line: codepoint fix only
    return normalized[::-1]  # pure-Arabic visual line: reverse to logical order
