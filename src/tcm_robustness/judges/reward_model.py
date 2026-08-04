"""Reward-model judge wrapper.

Same shape as LLMJudge but points at the RM endpoint and uses
prompts/templates/rm_judge/. The RM is also expected to emit
{"分数": ..., "理由": ...}; we share the same JSON parsing.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import JudgeConfig
from ..llm_client import AsyncChatClient
from ..prompts import render
from .llm_judge import JudgeOutcome, _parse_judge_payload

logger = logging.getLogger(__name__)


class RewardModelJudge:
    def __init__(self, judge_cfg: JudgeConfig) -> None:
        self._client = AsyncChatClient.from_judge(judge_cfg, role="reward_model")

    async def aclose(self) -> None:
        await self._client.aclose()

    async def score(self, indicator_template: str, **vars: Any) -> JudgeOutcome:
        """Render `prompts/templates/rm_judge/{indicator_template}.j2` and call the RM."""
        system = render("rm_judge", "system_rm")
        user = render("rm_judge", indicator_template, **vars)
        result = await self._client.chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ]
        )
        score, reason = _parse_judge_payload(result.text)
        if score is None:
            logger.warning(
                "reward_model could not parse score (template=%s)", indicator_template
            )
        return JudgeOutcome(
            score=score, reason=reason, raw_text=result.text, latency_s=result.latency_s
        )
