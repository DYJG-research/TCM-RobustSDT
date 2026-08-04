"""Aggregate per-item jsonl results into per-(model, indicator) summaries.

Reads results/{run_id}/{model}/{condition}.jsonl, where each row carries:
    {case_id, indicator, condition, output, score, ...}

Produces results/{run_id}/summary.json:
    {
      <model>: {
        <indicator>: {
          "n": int,
          "n_scored": int,
          "mean_score": float,            # mean of non-null scores
          "indicator_score": float,       # headline score in [0, 1] (higher = better)
          ...indicator-specific keys
        },
        ...
        "overall": float                  # mean of indicator_score over the 14 entries
      }
    }

Higher-is-better convention: indicator_score is always in [0, 1] with 1 = best.
Indicators 6 (logic_break_rate) and 8 (forgetting_rate) are error-rate metrics
in their raw form, so their indicator_score is `1 - mean_score`.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from pathlib import Path
from typing import Any

from .accuracy import accuracy
from .robust_accuracy import robust_accuracy

logger = logging.getLogger(__name__)


def _iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


SCORE_DECIMALS = 4


def _q(x: float | None) -> float | None:
    """Quantize a score to the standard 4-decimal precision."""
    return None if x is None else round(float(x), SCORE_DECIMALS)


ALL_INDICATORS = ("1", "2a", "2b", "3a", "3b", "4", "5", "6",
                  "7", "8", "9", "10", "11", "12")
ERROR_RATE_INDICATORS = {"6", "8"}  # higher mean_score = worse
# Rows tagged with these indicators are bookkeeping artifacts (shared
# generation outputs, combined-MCQ pre-split rows) rather than scored
# units of any single indicator. They are routed by dedicated branches
# below and must not surface as their own entry in the summary.
META_ROW_INDICATORS = {"longitudinal_gen", "robust_mcq"}
# Indicator 9 is per-turn 4-element fit, but the headline number must be
# case-mean (each long case contributes one point, not one point per turn).
CASE_MEAN_INDICATORS = {"9"}


def _headline_score(indicator: str, entry: dict[str, Any]) -> float | None:
    """Map per-indicator stats to a higher-is-better score in [0, 1]."""
    if indicator in ("1", "2b", "3b"):
        return entry.get("accuracy")
    if indicator in ("4", "5"):
        return entry.get("robust_accuracy")
    if indicator in CASE_MEAN_INDICATORS:
        # Per-turn rows are averaged within each case first; the headline
        # is the cross-case mean (set on entry["case_mean_score"] below).
        cm = entry.get("case_mean_score")
        if cm is None:
            return None
        if indicator in ERROR_RATE_INDICATORS:
            return max(0.0, min(1.0, 1.0 - cm))
        return cm
    raw = entry.get("mean_score")
    if raw is None:
        return None
    if indicator in ERROR_RATE_INDICATORS:
        return max(0.0, min(1.0, 1.0 - raw))
    return raw


def aggregate_run(run_dir: Path) -> dict[str, Any]:
    """Walk a run directory and produce a summary dict."""
    summary: dict[str, dict[str, Any]] = defaultdict(dict)

    # Indicator 4 takes the 证型 field only; indicator 5 averages over the
    # other 4 病机要素 fields. Both feed off rows tagged "robust_mcq".
    IND4_FIELDS = {"证型"}
    IND5_FIELDS = {"病因", "病机", "病性", "病位"}

    for model_dir in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        model = model_dir.name
        # Group rows by indicator first.
        by_indicator: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for jsonl in sorted(model_dir.glob("*.jsonl")):
            if jsonl.name == "failed.jsonl":
                continue
            for row in _iter_jsonl(jsonl):
                indicator = row.get("indicator")
                if indicator is None:
                    continue
                if indicator == "robust_mcq":
                    field = row.get("field")
                    if field in IND4_FIELDS:
                        by_indicator["4"].append(row)
                    elif field in IND5_FIELDS:
                        by_indicator["5"].append(row)
                    continue
                if indicator in META_ROW_INDICATORS:
                    # Bookkeeping rows (e.g. longitudinal_gen) are not
                    # scored units of any indicator — drop them so the
                    # summary only contains real entries.
                    continue
                by_indicator[indicator].append(row)

        for indicator, rows in sorted(by_indicator.items()):
            scores = [r["score"] for r in rows if isinstance(r.get("score"), (int, float))]
            entry: dict[str, Any] = {
                "n": len(rows),
                "n_scored": len(scores),
                "mean_score": _mean(scores),
            }

            if indicator in ("1", "2b", "3b"):
                preds = [r.get("predicted_letter") for r in rows]
                golds = [r.get("gold_letter") for r in rows if r.get("gold_letter")]
                if preds and golds and len(preds) == len(golds):
                    entry["accuracy"] = accuracy(preds, golds)

            elif indicator in CASE_MEAN_INDICATORS:
                # Per-turn rows -> average within each case_id, then
                # average those case-level scores. Each case contributes
                # equal weight, regardless of trajectory length.
                case_buckets: dict[str, list[float]] = defaultdict(list)
                for r in rows:
                    score = r.get("score")
                    if isinstance(score, (int, float)):
                        case_buckets[str(r.get("case_id"))].append(float(score))
                case_means = [
                    sum(scores) / len(scores)
                    for scores in case_buckets.values() if scores
                ]
                if case_means:
                    entry["case_mean_score"] = sum(case_means) / len(case_means)
                    entry["n_cases"] = len(case_means)

            elif indicator in ("4", "5"):
                # Group by (case_id, field) into N-repeat sets. For ind 4
                # this collapses to one bundle per case (only 证型); for
                # ind 5 it yields up to 4 bundles per case.
                bundles: dict[tuple, dict[str, Any]] = defaultdict(
                    lambda: {"preds": [], "gold": None}
                )
                for r in rows:
                    key = (r.get("case_id"), r.get("field"))
                    bundles[key]["preds"].append(r.get("predicted_letter"))
                    if r.get("gold_letter"):
                        bundles[key]["gold"] = r["gold_letter"]
                preds_per_q = [b["preds"] for b in bundles.values() if b["gold"]]
                golds = [b["gold"] for b in bundles.values() if b["gold"]]
                if golds:
                    entry["robust_accuracy"] = robust_accuracy(preds_per_q, golds)

            headline = _headline_score(indicator, entry)
            if headline is not None:
                entry["indicator_score"] = headline

            # Quantize all numeric score fields to 4 decimals at write time.
            for k in ("mean_score", "accuracy", "robust_accuracy",
                      "indicator_score", "case_mean_score"):
                if k in entry:
                    entry[k] = _q(entry[k])

            summary[model][indicator] = entry

        # Overall = mean of indicator_score over all 14 entries that produced
        # a headline score. Missing entries are skipped (not counted as 0).
        # Average over the un-quantized inner values has been rounded above,
        # so re-quantize the mean too.
        per_ind = [
            summary[model][k]["indicator_score"]
            for k in ALL_INDICATORS
            if k in summary[model] and "indicator_score" in summary[model][k]
        ]
        if per_ind:
            summary[model]["overall"] = _q(sum(per_ind) / len(per_ind))
            summary[model]["overall_n_indicators"] = len(per_ind)

    return dict(summary)


def write_summary(run_dir: Path) -> Path:
    summary = aggregate_run(run_dir)
    out = run_dir / "summary.json"
    with out.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    logger.info("wrote summary to %s", out)
    return out
