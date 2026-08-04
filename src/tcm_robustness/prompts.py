"""Prompt template loader.

Templates use simple `{var}` placeholders (NOT Jinja2 `{{ var }}` or
str.format()) because the prompt bodies contain literal JSON snippets with
many braces. We do a single pass of `text.replace("{var}", value)` per
explicitly-supplied keyword, leaving any unrecognized braces intact.

Templates live under prompts/templates/{generation,llm_judge,rm_judge}/.
"""

from __future__ import annotations

from functools import lru_cache

from .paths import PROMPTS_J2_DIR


@lru_cache(maxsize=128)
def _read_template(category: str, name: str) -> str:
    path = PROMPTS_J2_DIR / category / f"{name}.j2"
    return path.read_text(encoding="utf-8")


def render(category: str, name: str, **vars: object) -> str:
    """Render `prompts/templates/{category}/{name}.j2` by substituting `{var}`."""
    text = _read_template(category, name)
    for key, value in vars.items():
        placeholder = "{" + key + "}"
        text = text.replace(placeholder, str(value) if value is not None else "")
    return text
