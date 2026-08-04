"""Analyze probe dumps and recommend response_style / disable_thinking_strategy.

Stage-style analyzer:
  Walks probe/style/*.json and decides each model's response_style by
  inspecting raw message fields. Produces probe/style_analysis.json and a
  ready-to-paste config/local.yaml fragment at probe/recommended_local.yaml.

Stage-disable analyzer:
  Walks probe/disable/*.json and, for every (model, strategy) pair, computes
  thinking-signal volume. The strategy with the largest reduction relative
  to the stage-style baseline (and ideally zero remaining signal) wins.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ..paths import PROBE_DIR

logger = logging.getLogger(__name__)


REASONING_KEYS = ("reasoning_content", "reasoning", "thinking")
_THINK_TAG_RE = re.compile(r"<think\b", re.IGNORECASE)
_MARK_RE = re.compile(r"\*{0,2}\s*思考\s*\*{0,2}\s*[:：]")


@dataclass
class ThinkingSignals:
    has_reasoning_field: bool
    reasoning_field_keys: list[str]
    reasoning_field_chars: int
    has_think_tag: bool
    has_marker: bool
    content_chars: int
    think_block_chars: int  # length of <think>...</think> block, if any


def detect_thinking(raw: dict[str, Any]) -> ThinkingSignals:
    msg = ((raw.get("choices") or [{}])[0]).get("message") or {}
    content = msg.get("content") or ""
    keys_with_value: list[str] = []
    rf_chars = 0
    for k in REASONING_KEYS:
        v = msg.get(k)
        if isinstance(v, str) and v.strip():
            keys_with_value.append(k)
            rf_chars += len(v)

    block_chars = 0
    m = re.search(r"<think\b[^>]*>([\s\S]*?)</think>", content, re.IGNORECASE)
    if m:
        block_chars = len(m.group(1))

    return ThinkingSignals(
        has_reasoning_field=bool(keys_with_value),
        reasoning_field_keys=keys_with_value,
        reasoning_field_chars=rf_chars,
        has_think_tag=bool(_THINK_TAG_RE.search(content)),
        has_marker=bool(_MARK_RE.search(content)),
        content_chars=len(content),
        think_block_chars=block_chars,
    )


def _infer_style(signals_per_sample: list[ThinkingSignals]) -> str:
    if any(s.has_reasoning_field for s in signals_per_sample):
        return "reasoning_field"
    if any(s.has_think_tag or s.has_marker for s in signals_per_sample):
        return "think_tag_strip"
    return "plain"


def _signal_volume(s: ThinkingSignals) -> int:
    """A scalar that is 0 iff there is no thinking signal at all."""
    return s.reasoning_field_chars + s.think_block_chars + (
        100 if s.has_marker and s.think_block_chars == 0 else 0
    )


def _load_dump(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


# ---- Stage A: response style -------------------------------------------------


def analyze_style() -> dict[str, Any]:
    """Decide response_style per model from probe/style/*.json."""
    style_dir = PROBE_DIR / "style"
    if not style_dir.exists():
        raise FileNotFoundError(f"{style_dir} missing - run probe --stage style first")

    by_model: dict[str, list[ThinkingSignals]] = {}
    sample_records: dict[str, list[dict[str, Any]]] = {}
    for path in sorted(style_dir.glob("*.json")):
        rec = _load_dump(path)
        model_id = rec.get("model_id") or path.stem.split("__")[0]
        if "error" in rec or "raw" not in rec:
            sample_records.setdefault(model_id, []).append(
                {"sample_id": rec.get("sample_id"), "error": rec.get("error", "no raw")}
            )
            continue
        sig = detect_thinking(rec["raw"])
        by_model.setdefault(model_id, []).append(sig)
        sample_records.setdefault(model_id, []).append(
            {"sample_id": rec.get("sample_id"), **sig.__dict__}
        )

    out: dict[str, Any] = {}
    for model_id, sigs in by_model.items():
        out[model_id] = {
            "response_style": _infer_style(sigs),
            "has_thinking": any(
                s.has_reasoning_field or s.has_think_tag or s.has_marker for s in sigs
            ),
            "samples": sample_records.get(model_id, []),
        }
    # Models that only produced errors still get an entry.
    for model_id, recs in sample_records.items():
        out.setdefault(model_id, {
            "response_style": "plain",
            "has_thinking": False,
            "samples": recs,
            "warning": "no successful response - defaulting to plain",
        })
    return out


# ---- Stage B: disable-thinking strategies ------------------------------------


def analyze_disable() -> dict[str, Any]:
    """Pick the best disable_thinking_strategy per model from probe/disable/*.json."""
    disable_dir = PROBE_DIR / "disable"
    if not disable_dir.exists():
        return {}

    # Baseline (stage-style) signal per (model, sample_id), used as denominator.
    style_dir = PROBE_DIR / "style"
    baseline: dict[tuple[str, str], int] = {}
    for path in sorted(style_dir.glob("*.json")) if style_dir.exists() else []:
        rec = _load_dump(path)
        if "raw" not in rec:
            continue
        sig = detect_thinking(rec["raw"])
        baseline[(rec.get("model_id"), rec.get("sample_id"))] = _signal_volume(sig)

    # Group disable dumps by (model, strategy).
    by_pair: dict[tuple[str, str], list[tuple[str, ThinkingSignals]]] = {}
    for path in sorted(disable_dir.glob("*.json")):
        rec = _load_dump(path)
        if "raw" not in rec:
            continue
        key = (rec.get("model_id"), rec.get("strategy"))
        sig = detect_thinking(rec["raw"])
        by_pair.setdefault(key, []).append((rec.get("sample_id"), sig))

    out: dict[str, Any] = {}
    for (model_id, strategy), entries in by_pair.items():
        per_sample = []
        residual_total = 0
        baseline_total = 0
        for sample_id, sig in entries:
            r = _signal_volume(sig)
            b = baseline.get((model_id, sample_id), 0)
            residual_total += r
            baseline_total += b
            per_sample.append({
                "sample_id": sample_id,
                "baseline_signal": b,
                "residual_signal": r,
                "fully_silenced": (r == 0),
            })
        # Strategy is effective if every sample's signal dropped to 0,
        # OR baseline_total was 0 (model had no thinking to begin with).
        effective = baseline_total == 0 or all(s["fully_silenced"] for s in per_sample)
        # Reduction ratio (informational).
        reduction = 1.0 if baseline_total == 0 else max(
            0.0, 1.0 - (residual_total / baseline_total)
        )
        out.setdefault(model_id, {})[strategy] = {
            "effective": effective,
            "reduction": round(reduction, 3),
            "baseline_total": baseline_total,
            "residual_total": residual_total,
            "samples": per_sample,
        }

    # Pick the best strategy per model.
    recommendations: dict[str, str] = {}
    for model_id, by_strategy in out.items():
        # Prefer fully-effective; among ties prefer the one tried first (config order).
        best = None
        for strat, info in by_strategy.items():
            if info["effective"]:
                best = strat
                break
        if best is None:
            # No strategy fully silenced thinking; pick the largest reduction.
            best = max(by_strategy, key=lambda s: by_strategy[s]["reduction"])
        recommendations[model_id] = best
    return {"per_strategy": out, "recommended": recommendations}


# ---- Emit recommended local.yaml fragment ------------------------------------


def write_recommendation(
    style_analysis: dict[str, Any],
    disable_analysis: dict[str, Any],
) -> Path:
    """Emit a paste-ready local.yaml fragment to probe/recommended_local.yaml."""
    fragment: dict[str, Any] = {"endpoints": {"general": {}, "tcm": {}}}
    # We don't know which group each model belongs to from the probe alone;
    # write under both for the user to merge - or rely on caller to know.
    # For simplicity, place every entry under endpoints.<group> using the
    # default config to disambiguate.
    from ..config import load_config
    cfg = load_config()
    name_to_group: dict[str, str] = {}
    for n in cfg.endpoints.general:
        name_to_group[n] = "general"
    for n in cfg.endpoints.tcm:
        name_to_group[n] = "tcm"

    recommended_disable = (disable_analysis or {}).get("recommended", {})
    for model_id, info in style_analysis.items():
        group = name_to_group.get(model_id, "general")
        entry: dict[str, Any] = {"response_style": info["response_style"]}
        if info["has_thinking"]:
            entry["disable_thinking_strategy"] = recommended_disable.get(
                model_id, "none"
            )
        else:
            entry["disable_thinking_strategy"] = "none"
        fragment["endpoints"][group][model_id] = entry

    out_path = PROBE_DIR / "recommended_local.yaml"
    out_path.write_text(
        yaml.safe_dump(fragment, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return out_path


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage", choices=("style", "disable", "both"), default="both"
    )
    args = parser.parse_args()

    style = {}
    disable = {}
    if args.stage in ("style", "both"):
        style = analyze_style()
        (PROBE_DIR / "style_analysis.json").write_text(
            json.dumps(style, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"wrote {PROBE_DIR / 'style_analysis.json'}")
    if args.stage in ("disable", "both"):
        disable = analyze_disable()
        (PROBE_DIR / "disable_analysis.json").write_text(
            json.dumps(disable, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"wrote {PROBE_DIR / 'disable_analysis.json'}")
    if style:
        rec_path = write_recommendation(style, disable)
        print(f"wrote {rec_path}")
        print("\nrecommended:")
        for m, info in style.items():
            ds = (disable.get("recommended", {}) or {}).get(m, "none")
            print(
                f"  {m}: response_style={info['response_style']}, "
                f"has_thinking={info['has_thinking']}, "
                f"disable_thinking_strategy={ds}"
            )


if __name__ == "__main__":
    main()
