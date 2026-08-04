"""Build per-item generation calls for indicators 1, 2b, 3b (single-pass MCQ).

Each indicator queries one of the five fields {证型, 病因, 病机, 病性, 病位}.
For now, we evaluate `证型` as the primary field for each MCQ-only condition.

Indicator 4 / 5 are handled separately (combined 5-field MCQ + N=3 repeats).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ...prompts import render
from ...tasks.registry import IndicatorSpec


@dataclass
class MCQItem:
    case_id: str
    indicator: str
    condition: str
    field: str
    gold_letter: str
    options: dict[str, str]
    messages: list[dict[str, str]]

    def key(self) -> str:
        return f"{self.indicator}|{self.case_id}|{self.field}"


def build_single_field_mcq_items(
    spec: IndicatorSpec,
    cases: list[dict[str, Any]],
    *,
    field: str = "证型",
) -> list[MCQItem]:
    """One MCQ call per case, asking about `field`."""
    items: list[MCQItem] = []
    for case in cases:
        options = case[f"{field}选项"]
        gold = case.get(f"{field}答案")
        if gold is None:
            # Conditions like incomplete/oral/conflict only ship 证型答案 by design.
            continue
        user = render(
            "generation",
            "user_single_field_mcq",
            case_text=case["病例"],
            opt_A=options.get("A", ""),
            opt_B=options.get("B", ""),
            opt_C=options.get("C", ""),
            opt_D=options.get("D", ""),
            opt_E=options.get("E", ""),
        )
        system = render("generation", "system_single_mcq")
        items.append(
            MCQItem(
                case_id=str(case["case_id"]),
                indicator=spec.indicator,
                condition=spec.condition,
                field=field,
                gold_letter=str(gold).strip().upper(),
                options=dict(options),
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
        )
    return items
