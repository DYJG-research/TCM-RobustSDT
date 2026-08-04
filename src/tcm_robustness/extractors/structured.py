"""Extract the 9 longitudinal-output fields from a model response.

Expected fields (per FINAL §4.4):
  中医证型, 分析, 本轮变化要点, 病因, 病机, 病性, 病位, 调方, 方剂配伍规律.

Strategy:
  1. Try to locate a JSON object in the response and parse it.
  2. Fall back to regex line scraping for `字段: 值` patterns.

Returns a dict; missing fields are populated with empty strings so callers
can rely on a stable shape.
"""

from __future__ import annotations

import json
import re
from typing import Any

LONGITUDINAL_FIELDS: tuple[str, ...] = (
    "中医证型",
    "分析",
    "本轮变化要点",
    "病因",
    "病机",
    "病性",
    "病位",
    "调方",
    "方剂配伍规律",
)

_JSON_BLOCK_RE = re.compile(r"\{[\s\S]*\}", re.DOTALL)
_FIELD_LINE_RE = re.compile(
    r"[\"\']?(?P<key>中医证型|分析|本轮变化要点|病因|病机|病性|病位|方剂配伍规律|调方)[\"\']?\s*[:：]\s*"
    r"[\"\']?(?P<val>.+?)[\"\']?\s*(?=$|\n[\"\']?(?:中医证型|分析|本轮变化要点|病因|病机|病性|病位|方剂配伍规律|调方)[\"\']?\s*[:：])",
    re.DOTALL,
)


def _empty_record() -> dict[str, str]:
    return {f: "" for f in LONGITUDINAL_FIELDS}


def _try_parse_json(text: str) -> dict[str, Any] | None:
    """Find the first balanced JSON object in text and parse it."""
    # Fast path: text already is JSON.
    s = text.strip()
    if s.startswith("{") and s.endswith("}"):
        try:
            return json.loads(s)
        except Exception:
            pass
    # Fenced ```json ... ```.
    fenced = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text, re.DOTALL)
    if fenced:
        try:
            return json.loads(fenced.group(1))
        except Exception:
            pass
    # Greedy match on the first `{` to the last `}`.
    m = _JSON_BLOCK_RE.search(text)
    if m:
        candidate = m.group(0)
        try:
            return json.loads(candidate)
        except Exception:
            return None
    return None


def extract_longitudinal_fields(text: str) -> dict[str, str]:
    """Return a 9-field dict; missing fields default to empty strings."""
    out = _empty_record()
    if not text:
        return out

    parsed = _try_parse_json(text)
    if isinstance(parsed, dict):
        for key in LONGITUDINAL_FIELDS:
            value = parsed.get(key)
            if value is None:
                continue
            out[key] = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        if any(out.values()):
            return out

    # Fallback: line scraping.
    for m in _FIELD_LINE_RE.finditer(text):
        key = m.group("key")
        val = m.group("val").strip().strip('"').strip("'").strip()
        if key in out and not out[key]:
            out[key] = val
    return out
