"""Probe runner: capture each model's raw output style and try to disable thinking.

Two stages:
  --stage style    For every endpoint, send 2 reference samples WITHOUT
                   injecting any disable_thinking_strategy. Dump the raw
                   response JSON to probe/style/{model}__{sample_id}.json.
                   The user reads these and fills `response_style` and
                   `disable_thinking_strategy` in config/local.yaml.

  --stage disable  For models the user marks as "has thinking and may be
                   disabled", try one or more strategies and dump
                   probe/disable/{model}__{strategy}__{sample_id}.json so the
                   user can compare against the style dump.

Two reference samples (per FINAL §12 isolation):
  sample 1  - 残缺病例辨证 MCQ (indicator 2b) on incomplete.jsonl[0]
  sample 2  - 长程辨证开放生成 (9 fields) on longitudinal.json[0].trajectory[1]
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import logging
from pathlib import Path
from typing import Any

from ..config import EndpointConfig, load_config
from ..data.loader import load_longitudinal, load_single_visit
from ..llm_client import AsyncChatClient
from ..logging_setup import setup_logging
from ..paths import PROBE_DIR, ensure_runtime_dirs
from ..prompts import render

logger = logging.getLogger(__name__)


# Strategy candidates per model id; used in stage=disable.
DEFAULT_DISABLE_STRATEGIES: dict[str, list[str]] = {
    "deepseek-v4-pro": ["extra_body_enable_thinking"],
    "qwen3.7-max": ["extra_body_enable_thinking"],
    "GLM-5.1": ["extra_body_enable_thinking"],
    "Kimi-k2.6": ["extra_body_enable_thinking"],
    "Doubao-Seed-2.0-lite": ["reasoning_effort_minimal"],
    "HuatuoGPT-o1-7B": ["extra_body_chat_template", "extra_body_enable_thinking"],
    "BianCang-Qwen2.5-7B": ["extra_body_chat_template", "extra_body_enable_thinking"],
    "Sunsimiao-Qwen2-7B": ["extra_body_chat_template", "extra_body_enable_thinking"],
    "ShizhenGPT-32B-LLM3": ["extra_body_chat_template", "extra_body_enable_thinking"],
    "Zhongjing-GPT-13B": ["extra_body_chat_template", "extra_body_enable_thinking"],
    # Skipped: gemini-3.5-flash, gpt-5.5
}


def _build_samples(cfg) -> list[dict[str, Any]]:
    incomplete = load_single_visit("incomplete", cfg)[0]
    longitudinal = load_longitudinal(cfg)[0]
    if len(longitudinal["trajectory"]) >= 2:
        turn = longitudinal["trajectory"][1]
    else:
        turn = longitudinal["trajectory"][0]

    options = incomplete["证型选项"]
    sample_mcq = {
        "sample_id": "incomplete_2b_first",
        "messages": [
            {
                "role": "system",
                "content": render("generation", "system_single_mcq"),
            },
            {
                "role": "user",
                "content": render(
                    "generation",
                    "user_single_field_mcq",
                    case_text=incomplete["病例"],
                    opt_A=options.get("A", ""),
                    opt_B=options.get("B", ""),
                    opt_C=options.get("C", ""),
                    opt_D=options.get("D", ""),
                    opt_E=options.get("E", ""),
                ),
            },
        ],
    }
    sample_longitudinal = {
        "sample_id": "longitudinal_9fields_first",
        "messages": [
            {
                "role": "system",
                "content": render("generation", "system_longitudinal_open"),
            },
            {
                "role": "user",
                "content": render(
                    "generation",
                    "user_longitudinal_common",
                    history_text=turn["历史信息"],
                    case=turn["本轮病例"],
                ),
            },
        ],
    }
    return [sample_mcq, sample_longitudinal]


def _override_strategy(ep: EndpointConfig, strategy: str) -> EndpointConfig:
    new = copy.deepcopy(ep)
    new.disable_thinking_strategy = strategy  # type: ignore[assignment]
    return new


async def _dump_one(
    model_id: str,
    ep: EndpointConfig,
    sample: dict[str, Any],
    out_dir: Path,
    *,
    strategy_label: str | None = None,
) -> None:
    label = strategy_label or "raw"
    out_path = (
        out_dir / f"{model_id}__{label}__{sample['sample_id']}.json"
        if strategy_label is not None
        else out_dir / f"{model_id}__{sample['sample_id']}.json"
    )
    if out_path.exists():
        logger.info("skip existing %s", out_path.name)
        return
    client = AsyncChatClient.from_endpoint(ep, role=f"probe::{model_id}")
    try:
        result = await client.chat(sample["messages"])
        record = {
            "model_id": model_id,
            "sample_id": sample["sample_id"],
            "strategy": strategy_label or "none-noprobe",
            "response_style_assumed": ep.response_style,
            "raw": result.raw,
            "normalized_text": result.text,
            "latency_s": result.latency_s,
        }
    except Exception as e:
        record = {
            "model_id": model_id,
            "sample_id": sample["sample_id"],
            "strategy": strategy_label or "none-noprobe",
            "error": repr(e),
        }
    finally:
        await client.aclose()
    out_path.write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    logger.info("wrote %s", out_path.name)


def _filter_endpoints(cfg, requested: list[str] | None) -> dict[str, EndpointConfig]:
    all_eps = cfg.endpoints.all()
    if not requested or "all" in requested:
        return all_eps
    out: dict[str, EndpointConfig] = {}
    for name in requested:
        if name not in all_eps:
            raise ValueError(f"unknown model id: {name}")
        out[name] = all_eps[name]
    return out


async def run_stage_style(cfg, models: list[str] | None = None) -> None:
    out_dir = PROBE_DIR / "style"
    out_dir.mkdir(parents=True, exist_ok=True)
    samples = _build_samples(cfg)
    endpoints = _filter_endpoints(cfg, models)
    tasks = []
    for model_id, ep in endpoints.items():
        ep_no_disable = _override_strategy(ep, "none")
        for sample in samples:
            tasks.append(_dump_one(model_id, ep_no_disable, sample, out_dir))
    await asyncio.gather(*tasks)


async def run_stage_disable(cfg, models: list[str] | None = None) -> None:
    out_dir = PROBE_DIR / "disable"
    out_dir.mkdir(parents=True, exist_ok=True)
    samples = _build_samples(cfg)
    endpoints = _filter_endpoints(cfg, models)
    tasks = []
    for model_id, ep in endpoints.items():
        strategies = DEFAULT_DISABLE_STRATEGIES.get(model_id)
        if not strategies:
            logger.info("no disable strategies for %s; skipping", model_id)
            continue
        for strategy in strategies:
            ep_with = _override_strategy(ep, strategy)
            for sample in samples:
                tasks.append(
                    _dump_one(
                        model_id, ep_with, sample, out_dir, strategy_label=strategy
                    )
                )
    await asyncio.gather(*tasks)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("style", "disable"),
        required=True,
        help="style = capture raw output style; disable = try disable-thinking strategies",
    )
    parser.add_argument(
        "--models",
        nargs="*",
        default=None,
        help="Restrict probe to specific model ids (default: all configured endpoints).",
    )
    args = parser.parse_args()

    cfg = load_config()
    ensure_runtime_dirs()
    run_id = setup_logging(
        run_id=f"probe-{args.stage}",
        console_level=cfg.run.log_level_console,
        file_level=cfg.run.log_level_file,
        redaction_patterns=cfg.redaction.patterns,
    )
    logger.info("probe run_id=%s stage=%s", run_id, args.stage)
    if args.stage == "style":
        asyncio.run(run_stage_style(cfg, models=args.models))
    else:
        asyncio.run(run_stage_disable(cfg, models=args.models))

    # Auto-analyze and emit a paste-ready local.yaml fragment.
    from . import probe_analyze
    style = probe_analyze.analyze_style()
    (PROBE_DIR / "style_analysis.json").write_text(
        json.dumps(style, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    disable = {}
    if args.stage == "disable":
        disable = probe_analyze.analyze_disable()
        (PROBE_DIR / "disable_analysis.json").write_text(
            json.dumps(disable, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    rec_path = probe_analyze.write_recommendation(style, disable)
    logger.info("auto-analysis complete; recommendations at %s", rec_path)
    for m, info in style.items():
        ds = (disable.get("recommended", {}) or {}).get(m, "none")
        logger.info(
            "  %s: response_style=%s has_thinking=%s disable_thinking_strategy=%s",
            m, info["response_style"], info["has_thinking"], ds,
        )


if __name__ == "__main__":
    main()
