"""LLM-judge wrapper.

Renders one of the indicator-specific user prompts (e.g.
prompts/templates/llm_judge/user_ind2a_oral_normalization.j2) plus the
shared system prompt, sends them to the judge endpoint, parses
{"分数": ..., "理由": ...} from the response, and returns a JudgeOutcome.

The wrapper never logs `model_name` or `base_url`; the underlying
AsyncChatClient is opened with role="llm_judge", so all log lines are
de-identified.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from ..config import JudgeConfig
from ..llm_client import AsyncChatClient
from ..prompts import render

logger = logging.getLogger(__name__)


@dataclass
class JudgeOutcome:
    score: float | None
    reason: str
    raw_text: str
    latency_s: float


_SCORE_KEYS = ("分数", "score")
_REASON_KEYS = ("理由", "reason")
_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.DOTALL | re.IGNORECASE)
_LEADING_THINK_RE = re.compile(r"^\s*</think>", re.IGNORECASE)


def _coerce_score(value: Any) -> float | None:
    if value is None:
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if not 0.0 <= score <= 1.0:
        return max(0.0, min(1.0, score))
    return score


def _iter_balanced_json_objects(text: str) -> list[str]:
    """Yield top-level balanced {...} substrings, in left-to-right order.

    Tracks brace depth while respecting JSON string literals so braces inside
    strings don't shift depth. Returns every top-level object found, not just
    the first — judges that emit example JSON inside their reasoning leave
    multiple candidates, and we want the LAST one (the real verdict).
    """
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] != "{":
            i += 1
            continue
        depth = 0
        in_str = False
        esc = False
        start = i
        while i < n:
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        out.append(text[start : i + 1])
                        i += 1
                        break
            i += 1
        else:
            break
    return out


def _parse_judge_payload(text: str) -> tuple[float | None, str]:
    """Pull `分数` / `理由` out of the judge's reply.

    Robust against two judge quirks:
      1. <think>...</think> blocks (sometimes with a missing opening tag) that
         may themselves contain example JSON.
      2. Multiple JSON-looking blocks in the reply — the verdict is always the
         LAST balanced top-level object, so we walk all candidates and pick
         the last one whose parse yields a score field.
    """
    cleaned = _THINK_BLOCK_RE.sub("", text)
    cleaned = _LEADING_THINK_RE.sub("", cleaned)

    candidates = _iter_balanced_json_objects(cleaned)
    parsed_dicts: list[dict[str, Any]] = []
    for raw in candidates:
        try:
            obj = json.loads(raw)
        except Exception:
            continue
        if isinstance(obj, dict):
            parsed_dicts.append(obj)

    chosen: dict[str, Any] | None = None
    for obj in reversed(parsed_dicts):
        if any(k in obj for k in _SCORE_KEYS):
            chosen = obj
            break
    if chosen is None and parsed_dicts:
        chosen = parsed_dicts[-1]

    if chosen is None:
        return None, cleaned.strip()

    score: float | None = None
    for k in _SCORE_KEYS:
        if k in chosen:
            score = _coerce_score(chosen[k])
            break
    reason = ""
    for k in _REASON_KEYS:
        if k in chosen:
            reason = str(chosen[k])
            break
    return score, reason


class LLMJudge:
    """Thin wrapper over AsyncChatClient that scores one item per call."""

    def __init__(self, judge_cfg: JudgeConfig) -> None:
        self._client = AsyncChatClient.from_judge(judge_cfg, role="llm_judge")

    async def aclose(self) -> None:
        await self._client.aclose()

    async def score(self, indicator_template: str, **vars: Any) -> JudgeOutcome:
        """Render `prompts/templates/llm_judge/{indicator_template}.j2` and call the judge."""
        system = render("llm_judge", "system_llm_judge")
        user = render("llm_judge", indicator_template, **vars)
        result = await self._client.chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ]
        )
        score, reason = _parse_judge_payload(result.text)
        if score is None:
            logger.warning(
                "llm_judge could not parse score (template=%s)", indicator_template
            )
        return JudgeOutcome(
            score=score, reason=reason, raw_text=result.text, latency_s=result.latency_s
        )
