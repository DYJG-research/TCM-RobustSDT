"""Markdown copies under prompts/markdown/ must match prompts/templates/ verbatim.

prompts/markdown is for human review; if it drifts from the j2 templates,
review feedback applies to the wrong version of a prompt.
"""

from __future__ import annotations

import re
from pathlib import Path

from tcm_robustness.paths import PROMPTS_DIR


CATEGORIES = ("generation", "llm_judge", "rm_judge")


def _strip_md_wrapper(md_text: str) -> str:
    """Markdown copies wrap the j2 body in fenced text. Pull the inner block."""
    fenced = re.search(r"```\s*\n(.*?)\n```", md_text, re.DOTALL)
    if fenced:
        return fenced.group(1)
    return md_text


def test_markdown_matches_template():
    md_root = PROMPTS_DIR / "markdown"
    j2_root = PROMPTS_DIR / "templates"
    if not md_root.exists():
        # Markdown copies are optional; skip if directory missing.
        return
    mismatches: list[str] = []
    for category in CATEGORIES:
        for j2_path in (j2_root / category).glob("*.j2"):
            md_path = md_root / category / (j2_path.stem + ".md")
            if not md_path.exists():
                mismatches.append(f"missing markdown copy: {md_path}")
                continue
            j2_body = j2_path.read_text(encoding="utf-8").strip()
            md_body = _strip_md_wrapper(md_path.read_text(encoding="utf-8")).strip()
            if j2_body != md_body:
                mismatches.append(f"drift: {md_path.name}")
    assert not mismatches, "\n".join(mismatches)
