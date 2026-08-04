"""Extract single-letter MCQ answers from free-form model output.

Strategy (in order):
  1. Strict regex looking for `答案[:：]` followed by a letter A-E.
  2. Last standalone letter token A-E in the text.
  3. First letter A-E surrounded by punctuation/whitespace.
Returns None when nothing matches.
"""

from __future__ import annotations

import re

_ANSWER_PREFIX_RE = re.compile(r"答案\s*[:：]\s*([A-E])", re.IGNORECASE)
_LETTER_TOKEN_RE = re.compile(r"(?<![A-Za-z])([A-E])(?![A-Za-z])")


def extract_mcq_letter(text: str) -> str | None:
    """Return one of {A,B,C,D,E} or None."""
    if not text:
        return None
    m = _ANSWER_PREFIX_RE.search(text)
    if m:
        return m.group(1).upper()
    matches = _LETTER_TOKEN_RE.findall(text)
    if matches:
        # Last occurrence; models often restate the answer at the end.
        return matches[-1].upper()
    return None
