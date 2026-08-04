"""Indicators 4 and 5: combined 5-field MCQ with N=3 deterministic repeats.

Per FINAL §1, indicators 4 (证型鲁棒准确率) and 5 (病机要素鲁棒准确率) share
the *same* generation calls — one combined 5-field MCQ per (case, repeat).
They diverge only at aggregation time: 4 averages S_q over the 证型 field
only, 5 averages over 病因/病机/病性/病位.

To avoid double-billing the model, this builder tags items with the shared
label "robust_mcq" in both the shuffle seed and the row key, regardless of
which IndicatorSpec triggered the build. The runner writes to a shared
sink file, and aggregator splits rows by field for indicator 4 vs 5.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ...data.mcq_shuffle import shuffle_options
from ...prompts import render
from ...tasks.registry import IndicatorSpec

FIELDS = ("证型", "病因", "病机", "病性", "病位")
FIELD_TO_VAR_PREFIX = {
    "证型": "syn",
    "病因": "cause",
    "病机": "mech",
    "病性": "nature",
    "病位": "location",
}


SHARED_LABEL = "robust_mcq"


@dataclass
class RobustMCQItem:
    case_id: str
    indicator: str
    condition: str
    repeat_idx: int
    field_to_letter: dict[str, str]
    field_to_options: dict[str, dict[str, str]]
    messages: list[dict[str, str]]

    def key(self) -> str:
        # Shared between indicators 4 and 5 — both consume the same generation.
        return f"{SHARED_LABEL}|{self.case_id}|repeat={self.repeat_idx}"


def build_robust_mcq_items(
    spec: IndicatorSpec,
    cases: list[dict[str, Any]],
    *,
    salt: str,
) -> list[RobustMCQItem]:
    items: list[RobustMCQItem] = []
    for case in cases:
        # Cases that lack any of the 5 fields are skipped.
        missing = [
            f for f in FIELDS if f"{f}选项" not in case or f"{f}答案" not in case
        ]
        if missing:
            continue
        for repeat_idx in range(spec.n_repeats):
            field_to_options: dict[str, dict[str, str]] = {}
            field_to_letter: dict[str, str] = {}
            for field in FIELDS:
                shuffled, new_letter = shuffle_options(
                    case[f"{field}选项"],
                    str(case[f"{field}答案"]).strip().upper(),
                    case_id=str(case["case_id"]),
                    indicator=f"{SHARED_LABEL}:{field}",
                    repeat_idx=repeat_idx,
                    salt=salt,
                )
                field_to_options[field] = shuffled
                field_to_letter[field] = new_letter
            user_vars: dict[str, str] = {"case_text": case["病例"]}
            for field in FIELDS:
                prefix = FIELD_TO_VAR_PREFIX[field]
                opts = field_to_options[field]
                for letter in ("A", "B", "C", "D", "E"):
                    user_vars[f"{prefix}_opt_{letter}"] = opts.get(letter, "")
            user = render("generation", "user_ind4_5_combined_mcq", **user_vars)
            system = render("generation", "system_combined_mcq")
            items.append(
                RobustMCQItem(
                    case_id=str(case["case_id"]),
                    indicator=spec.indicator,
                    condition=spec.condition,
                    repeat_idx=repeat_idx,
                    field_to_letter=field_to_letter,
                    field_to_options=field_to_options,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
            )
    return items
