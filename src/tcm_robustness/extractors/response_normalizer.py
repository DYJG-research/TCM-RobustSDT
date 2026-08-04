"""Normalize model API responses into a single final-answer string.

Three styles are supported, selected per endpoint via response_style:
  - plain:           choices[0].message.content is the final answer.
  - reasoning_field: response carries reasoning_content / reasoning / thinking
                     alongside content. Read content, drop reasoning.
  - think_tag_strip: content embeds <think>...</think> blocks or
                     **思考**: ... \n**回答**: ... markers. Strip them.
"""

from __future__ import annotations

import re
from typing import Any, Literal

ResponseStyle = Literal["plain", "reasoning_field", "think_tag_strip"]


_THINK_TAG_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.DOTALL | re.IGNORECASE)
_THINK_TAG_OPEN_ONLY_RE = re.compile(r"<think\b[^>]*>.*?(?=\n\s*\n|\Z)", re.DOTALL | re.IGNORECASE)
_MARK_THINK_REPLY_RE = re.compile(
    r"\*{0,2}\s*思考\s*\*{0,2}\s*[:：].*?\*{0,2}\s*回答\s*\*{0,2}\s*[:：]\s*",
    re.DOTALL,
)


def _extract_message(resp: dict[str, Any]) -> dict[str, Any]:
    choices = resp.get("choices") or []
    if not choices:
        return {}
    return choices[0].get("message") or {}


def _strip_think_tags(text: str) -> str:
    text = _THINK_TAG_RE.sub("", text)
    # Open <think> with no closing tag: drop everything up to the first blank line.
    text = _THINK_TAG_OPEN_ONLY_RE.sub("", text)
    # **思考**: ... **回答**: <answer>
    m = _MARK_THINK_REPLY_RE.search(text)
    if m:
        text = text[m.end():]
    return text.strip()


def normalize_response(resp: dict[str, Any], style: ResponseStyle) -> str:
    """Return the final user-visible answer string."""
    msg = _extract_message(resp)
    content = msg.get("content") or ""

    if style == "plain":
        return content.strip()

    if style == "reasoning_field":
        # content is already the answer; reasoning_content / reasoning /
        # thinking carry the chain-of-thought and are discarded.
        return content.strip()

    if style == "think_tag_strip":
        return _strip_think_tags(content)

    raise ValueError(f"Unknown response_style: {style!r}")
