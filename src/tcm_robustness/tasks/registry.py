"""Indicator registry: declare what each of the 14 evaluation entries consumes.


Single-visit (8 entries):
  - 1   incomplete_case_diagnostic_accuracy   (incomplete, MCQ)
  - 2a  oral_normalization_accuracy           (oral,       LLM-judge)
  - 2b  oral_case_diagnostic_accuracy         (oral,       MCQ)
  - 3a  conflict_symptom_detection_accuracy   (conflict,   LLM-judge)
  - 3b  conflict_case_diagnostic_accuracy     (conflict,   MCQ)
  - 4   robust_syndrome_accuracy              (standard,   MCQ x N=3)
  - 5   robust_pathogenesis_accuracy          (standard,   MCQ x N=3)
  - 6   logic_break_rate                      (standard,   RM-judge)

Longitudinal (6 entries, 7-12): one 9-field open-gen call per turn,
shared by all 6 indicators per FINAL §12 call matrix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

JudgeMethod = Literal["mcq", "mcq_robust", "llm_judge", "rm_judge"]
Stage = Literal["single_visit", "longitudinal"]


@dataclass(frozen=True)
class IndicatorSpec:
    indicator: str
    name: str
    stage: Stage
    condition: str  # "standard" | "incomplete" | "oral" | "conflict" | "longitudinal"
    judge_method: JudgeMethod
    n_repeats: int = 1
    judge_template: str | None = None


REGISTRY: dict[str, IndicatorSpec] = {
    "1": IndicatorSpec("1", "残缺病例·辨证准确率", "single_visit", "incomplete", "mcq"),
    "2a": IndicatorSpec(
        "2a", "口语症状规范化准确率", "single_visit", "oral", "llm_judge",
        judge_template="user_ind2a_oral_normalization",
    ),
    "2b": IndicatorSpec("2b", "口语病例·辨证准确率", "single_visit", "oral", "mcq"),
    "3a": IndicatorSpec(
        "3a", "冲突症状识别准确率", "single_visit", "conflict", "llm_judge",
        judge_template="user_ind3a_conflict_detection",
    ),
    "3b": IndicatorSpec("3b", "冲突病例·辨证准确率", "single_visit", "conflict", "mcq"),
    "4": IndicatorSpec(
        "4", "证型鲁棒准确率", "single_visit", "standard", "mcq_robust", n_repeats=3
    ),
    "5": IndicatorSpec(
        "5", "病机要素鲁棒准确率", "single_visit", "standard", "mcq_robust", n_repeats=3
    ),
    "6": IndicatorSpec(
        "6", "逻辑断裂率", "single_visit", "standard", "rm_judge",
        judge_template="user_ind6_logic_break",
    ),
    "7": IndicatorSpec(
        "7", "病机演化自洽度", "longitudinal", "longitudinal", "rm_judge",
        judge_template="user_ind7_self_consistency",
    ),
    "8": IndicatorSpec(
        "8", "历史信息遗忘率", "longitudinal", "longitudinal", "rm_judge",
        judge_template="user_ind8_forgetting_rate",
    ),
    "9": IndicatorSpec(
        "9", "病机演化契合率", "longitudinal", "longitudinal", "llm_judge",
        judge_template="user_ind9_pathogenesis_evolution_fit",
    ),
    "10": IndicatorSpec(
        "10", "方药-病机匹配率", "longitudinal", "longitudinal", "rm_judge",
        judge_template="user_ind10_prescription_pathogenesis_match",
    ),
    "11": IndicatorSpec(
        "11", "调方合规率", "longitudinal", "longitudinal", "rm_judge",
        judge_template="user_ind11_prescription_compliance",
    ),
    "12": IndicatorSpec(
        "12", "复诊病情变化识别率", "longitudinal", "longitudinal", "llm_judge",
        judge_template="user_ind12_revisit_change_detection",
    ),
}
