"""Main evaluation runner.

Orchestrates: data load -> per-indicator item build -> async generation
under each model's concurrency cap -> judge calls (LLM-judge or RM) for
non-MCQ indicators -> per-row jsonl append (resume-safe). A tqdm bar runs
per (model, indicator).

CLI:
    python -m tcm_robustness.runners.run_evaluation \
        --models all \
        --indicators 1 2b 3b 4 5 \
        [--limit 10]

Resume-safe: rerunning the same command picks up where it left off; the
sink dedups on (_key) which is `f"{indicator}|{case_id}|...."`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from tqdm.asyncio import tqdm_asyncio

from ..config import AppConfig, EndpointConfig, load_config
from ..data.loader import load_longitudinal, load_single_visit
from ..extractors import (
    extract_longitudinal_fields,
    extract_mcq_letter,
)
from ..judges import LLMJudge, RewardModelJudge
from ..llm_client import AsyncChatClient
from ..logging_setup import setup_logging
from ..paths import RESULTS_DIR, ensure_runtime_dirs
from ..prompts import render
from ..tasks.registry import REGISTRY, IndicatorSpec
from ..tasks.single_visit.mcq_tasks import build_single_field_mcq_items
from ..tasks.single_visit.robust_mcq_tasks import build_robust_mcq_items
from .persist import FailureSink, JsonlSink

logger = logging.getLogger(__name__)


_FIELD_LETTER_RE = re.compile(
    r"[\"\']?(?P<key>证型|病因|病机|病性|病位)[\"\']?\s*[:：]\s*[\"\']?(?P<val>[A-E])"
)


def _parse_combined_mcq(text: str) -> dict[str, str]:
    """Pull {field: letter} from the combined-5-fields response."""
    out: dict[str, str] = {}
    if not text:
        return out
    candidate = None
    s = text.strip()
    if s.startswith("{"):
        try:
            candidate = json.loads(s)
        except Exception:
            candidate = None
    if isinstance(candidate, dict):
        for k in ("证型", "病因", "病机", "病性", "病位"):
            v = candidate.get(k)
            if isinstance(v, str) and v.strip().upper() in {"A", "B", "C", "D", "E"}:
                out[k] = v.strip().upper()
        if out:
            return out
    for m in _FIELD_LETTER_RE.finditer(text):
        out[m.group("key")] = m.group("val").upper()
    return out


def _resolve_run_id(cfg: AppConfig) -> str:
    return cfg.run.run_id or datetime.now().strftime("%Y%m%d-%H%M%S")


def _select_models(
    cfg: AppConfig, requested: list[str]
) -> dict[str, EndpointConfig]:
    all_eps = cfg.endpoints.all()
    if not requested or "all" in requested:
        return all_eps
    out: dict[str, EndpointConfig] = {}
    for name in requested:
        if name not in all_eps:
            raise ValueError(f"unknown model id: {name}")
        out[name] = all_eps[name]
    return out


def _select_indicators(requested: list[str]) -> list[IndicatorSpec]:
    if not requested or "all" in requested:
        return list(REGISTRY.values())
    out = []
    for ind in requested:
        if ind not in REGISTRY:
            raise ValueError(f"unknown indicator: {ind}")
        out.append(REGISTRY[ind])
    return out


# ---- Per-indicator processing -----------------------------------------------


async def _run_single_field_mcq(
    spec: IndicatorSpec,
    cases: list[dict[str, Any]],
    *,
    client: AsyncChatClient,
    sink: JsonlSink,
    failed: FailureSink,
    model_id: str,
    limit: int | None,
    progress_desc: str,
) -> None:
    items = build_single_field_mcq_items(spec, cases, field="证型")
    if limit is not None:
        items = items[:limit]
    pending = [it for it in items if not sink.already_seen(it.key())]
    if not pending:
        logger.info("[%s] %s nothing pending (%d already done)", model_id, spec.indicator, len(items))
        return

    async def one(item):
        t0 = time.perf_counter()
        try:
            r = await client.chat(item.messages)
        except Exception as e:
            failed.append(f"{item.key()}|stage=generation", {
                "indicator": spec.indicator, "condition": spec.condition,
                "case_id": item.case_id, "stage": "generation",
                "error": repr(e), "model": model_id,
            })
            return
        letter = extract_mcq_letter(r.text)
        score = 1.0 if (letter and letter == item.gold_letter) else 0.0
        sink.append(item.key(), {
            "indicator": spec.indicator, "condition": spec.condition,
            "case_id": item.case_id, "field": item.field,
            "gold_letter": item.gold_letter, "predicted_letter": letter,
            "output": r.text, "score": score,
            "eval_time_s": time.perf_counter() - t0,
            "latency_s": r.latency_s, "attempts": r.attempts,
            "model": model_id,
        })

    await tqdm_asyncio.gather(*(one(it) for it in pending), desc=progress_desc)


async def _run_robust_mcq(
    spec: IndicatorSpec,
    cases: list[dict[str, Any]],
    *,
    client: AsyncChatClient,
    sink: JsonlSink,
    failed: FailureSink,
    model_id: str,
    salt: str,
    limit: int | None,
    progress_desc: str,
) -> None:
    items = build_robust_mcq_items(spec, cases, salt=salt)
    if limit is not None:
        items = items[: limit * spec.n_repeats]
    # Per-item gating: an item is "done" iff all 5 per-field rows landed on
    # disk. item.key() is only used as the generation/failure label and is
    # not itself written, so we can't filter on it.
    def _is_done(it):
        return all(
            sink.already_seen(f"robust_mcq|{it.case_id}|{f}|repeat={it.repeat_idx}")
            for f in it.field_to_letter
        )
    pending = [it for it in items if not _is_done(it)]
    if not pending:
        logger.info("[%s] %s nothing pending", model_id, spec.indicator)
        return

    async def one(item):
        t0 = time.perf_counter()
        try:
            r = await client.chat(item.messages)
        except Exception as e:
            failed.append(f"{item.key()}|stage=generation", {
                "indicator": "robust_mcq", "condition": spec.condition,
                "case_id": item.case_id, "repeat_idx": item.repeat_idx,
                "stage": "generation",
                "error": repr(e), "model": model_id,
            })
            return
        parsed = _parse_combined_mcq(r.text)
        # Emit one row per (case_id, repeat_idx, field) tagged "robust_mcq".
        # The aggregator splits by field: 证型 -> indicator 4,
        # 病因/病机/病性/病位 -> indicator 5.
        for field, gold_letter in item.field_to_letter.items():
            pred = parsed.get(field)
            score = 1.0 if (pred and pred == gold_letter) else 0.0
            row_key = f"robust_mcq|{item.case_id}|{field}|repeat={item.repeat_idx}"
            if sink.already_seen(row_key):
                continue
            sink.append(row_key, {
                "indicator": "robust_mcq", "condition": spec.condition,
                "case_id": item.case_id, "field": field,
                "question_key": field, "repeat_idx": item.repeat_idx,
                "gold_letter": gold_letter, "predicted_letter": pred,
                "output": r.text, "score": score,
                "eval_time_s": time.perf_counter() - t0,
                "latency_s": r.latency_s, "attempts": r.attempts,
                "model": model_id,
            })

    await tqdm_asyncio.gather(*(one(it) for it in pending), desc=progress_desc)


async def _run_open_gen_with_judge(
    spec: IndicatorSpec,
    cases: list[dict[str, Any]],
    *,
    client: AsyncChatClient,
    judge: LLMJudge | RewardModelJudge,
    sink: JsonlSink,
    failed: FailureSink,
    model_id: str,
    judge_template: str,
    limit: int | None,
    progress_desc: str,
) -> None:
    """Indicators 2a / 3a / 6: open-gen on a single visit, judged.

    Hooks vary slightly per indicator; we keep the wiring linear here.
    """
    if limit is not None:
        cases = cases[:limit]
    pending: list[dict[str, Any]] = []
    for case in cases:
        key = f"{spec.indicator}|{case.get('case_id')}"
        if not sink.already_seen(key):
            pending.append(case)
    if not pending:
        logger.info("[%s] %s nothing pending", model_id, spec.indicator)
        return

    async def one(case):
        case_id = str(case.get("case_id"))
        key = f"{spec.indicator}|{case_id}"
        t0 = time.perf_counter()

        # Build generation user prompt by indicator.
        if spec.indicator == "2a":
            gen_user = render("generation", "user_ind2a_oral_normalization", case=case["病例"])
            gen_system = render("generation", "system_single_open")
        elif spec.indicator == "3a":
            gen_user = render("generation", "user_ind3a_conflict_detection", case=case["病例"])
            gen_system = render("generation", "system_single_open")
        elif spec.indicator == "6":
            gen_user = render("generation", "user_ind6_logic_break", case=case["病例"])
            gen_system = render("generation", "system_single_open")
        else:
            raise ValueError(f"open-gen runner not configured for {spec.indicator}")

        try:
            r = await client.chat(
                [{"role": "system", "content": gen_system},
                 {"role": "user", "content": gen_user}]
            )
        except Exception as e:
            # Stage-suffixed failure key so a generation failure on attempt 1
            # cannot dedup-suppress a judge failure on attempt 2 (and vice versa).
            failed.append(f"{key}|stage=generation", {
                "indicator": spec.indicator, "condition": spec.condition,
                "case_id": case_id, "stage": "generation",
                "error": repr(e), "model": model_id,
            })
            return

        # Build judge variables by indicator.
        try:
            if spec.indicator == "2a":
                gold_norm = case.get("症状术语规范化", [])
                outcome = await judge.score(
                    judge_template,
                    oral_case_text=case["病例"],
                    standard_normalization_list=json.dumps(gold_norm, ensure_ascii=False),
                    candidate_normalization_list=r.text,
                )
            elif spec.indicator == "3a":
                gold_conflict = case.get("冲突症状", "")
                outcome = await judge.score(
                    judge_template,
                    conflict_case_text=case["病例"],
                    standard_conflict_symptom=gold_conflict,
                    candidate_conflict_symptom=r.text,
                )
            elif spec.indicator == "6":
                outcome = await judge.score(
                    judge_template,
                    case=case["病例"],
                    preds=r.text,
                )
            else:
                raise ValueError(f"judge config missing for {spec.indicator}")
        except Exception as e:
            failed.append(f"{key}|stage=judge", {
                "indicator": spec.indicator, "condition": spec.condition,
                "case_id": case_id, "stage": "judge",
                "error": repr(e), "model": model_id,
            })
            return

        sink.append(key, {
            "indicator": spec.indicator, "condition": spec.condition,
            "case_id": case_id, "output": r.text,
            "score": outcome.score, "reason": outcome.reason,
            "eval_time_s": time.perf_counter() - t0,
            "gen_latency_s": r.latency_s, "judge_latency_s": outcome.latency_s,
            "model": model_id,
        })

    await tqdm_asyncio.gather(*(one(c) for c in pending), desc=progress_desc)


async def _ensure_longitudinal_generation(
    cases: list[dict[str, Any]],
    *,
    client: AsyncChatClient,
    gen_sink: JsonlSink,
    failed: FailureSink,
    model_id: str,
    progress_desc: str,
) -> dict[str, dict[str, Any]]:
    """Step 1 of longitudinal evaluation, shared across indicators 7-12.

    Writes per-turn 9-field open-gen rows into a *single* sink file
    (`longitudinal__gen.jsonl`) so every indicator consumes the same
    candidate output. Returns an in-memory index keyed by f"{case_id}|t={t}".
    """
    gen_keys: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for case in cases:
        for turn in case["trajectory"]:
            gen_keys.append((case, turn))

    async def gen_one(case, turn):
        case_id = str(case["case_id"])
        t = turn["t"]
        key = f"gen|{case_id}|t={t}"
        if gen_sink.already_seen(key):
            return
        t0 = time.perf_counter()
        try:
            r = await client.chat([
                {"role": "system", "content": render("generation", "system_longitudinal_open")},
                {"role": "user", "content": render(
                    "generation", "user_longitudinal_common",
                    history_text=turn["历史信息"], case=turn["本轮病例"],
                )},
            ])
        except Exception as e:
            failed.append(f"{key}|stage=generation", {
                "indicator": "longitudinal_gen", "condition": "longitudinal",
                "case_id": case_id, "t": t, "stage": "generation",
                "error": repr(e), "model": model_id,
            })
            return
        fields = extract_longitudinal_fields(r.text)
        gen_sink.append(key, {
            "stage": "generation", "indicator": "longitudinal_gen",
            "condition": "longitudinal", "case_id": case_id, "t": t,
            "output": r.text, "fields": fields,
            "eval_time_s": time.perf_counter() - t0,
            "latency_s": r.latency_s, "attempts": r.attempts,
            "model": model_id,
        })

    pending = [(c, t) for c, t in gen_keys if not gen_sink.already_seen(
        f"gen|{c['case_id']}|t={t['t']}"
    )]
    if pending:
        await tqdm_asyncio.gather(
            *(gen_one(c, t) for c, t in pending),
            desc=f"{progress_desc}::gen",
        )
    else:
        logger.info("[%s] longitudinal generation already complete", model_id)

    # Re-load every gen row from disk into a key->row index.
    gen_by_key: dict[str, dict[str, Any]] = {}
    if gen_sink._path.exists():  # type: ignore[attr-defined]
        with gen_sink._path.open("r", encoding="utf-8") as f:  # type: ignore[attr-defined]
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("stage") == "generation":
                    gen_by_key[f"{row['case_id']}|t={row['t']}"] = row
    return gen_by_key


async def _run_longitudinal_judge(
    spec: IndicatorSpec,
    cases: list[dict[str, Any]],
    *,
    judge: LLMJudge | RewardModelJudge,
    judge_template: str,
    gen_by_key: dict[str, dict[str, Any]],
    sink: JsonlSink,
    failed: FailureSink,
    model_id: str,
    progress_desc: str,
) -> None:
    """Step 2 of longitudinal evaluation: per-indicator judging.

    Reads candidate fields from `gen_by_key` (built by
    `_ensure_longitudinal_generation`) and writes one row per scored unit
    into `sink`. The unit is per-turn for indicators 8/9/10/11/12 and
    per-case (final turn only) for indicator 7.
    """

    async def judge_one(case, turn):
        case_id = str(case["case_id"])
        t = turn["t"]
        key = f"{spec.indicator}|{case_id}|t={t}"
        if sink.already_seen(key):
            return
        gen_row = gen_by_key.get(f"{case_id}|t={t}")
        if not gen_row:
            return
        fields: dict[str, str] = gen_row.get("fields") or {}
        t0 = time.perf_counter()
        try:
            if spec.indicator == "7":
                # Trajectory-level: one score per case, fired on the last turn.
                last_t = case["trajectory"][-1]["t"]
                if t != last_t:
                    return
                trajectory_text = json.dumps(
                    [
                        {
                            "t": tt["t"],
                            "历史信息": tt["历史信息"],
                            "本轮病例": tt["本轮病例"],
                        }
                        for tt in case["trajectory"]
                    ],
                    ensure_ascii=False,
                )
                pathogenesis_trajectory = json.dumps(
                    [
                        {
                            "t": tt["t"],
                            "病因": gen_by_key.get(
                                f"{case_id}|t={tt['t']}", {}
                            ).get("fields", {}).get("病因", ""),
                            "病机": gen_by_key.get(
                                f"{case_id}|t={tt['t']}", {}
                            ).get("fields", {}).get("病机", ""),
                            "病性": gen_by_key.get(
                                f"{case_id}|t={tt['t']}", {}
                            ).get("fields", {}).get("病性", ""),
                            "病位": gen_by_key.get(
                                f"{case_id}|t={tt['t']}", {}
                            ).get("fields", {}).get("病位", ""),
                        }
                        for tt in case["trajectory"]
                    ],
                    ensure_ascii=False,
                )
                outcome = await judge.score(
                    judge_template,
                    trajectory_text=trajectory_text,
                    Analysis=pathogenesis_trajectory,
                )
            elif spec.indicator == "8":
                if t == 0:
                    return
                outcome = await judge.score(
                    judge_template,
                    case=turn["本轮病例"],
                    history_text=turn["历史信息"],
                    Analysis=fields.get("分析", ""),
                )
            elif spec.indicator == "9":
                # Per-turn 4-element fit: judge consumes the case timeline
                # (history + current) and the standard / candidate
                # 病因/病机/病性/病位 for THIS turn only. Aggregator averages
                # turn scores within each case (case-mean).
                trajectory_text = json.dumps(
                    [
                        {
                            "t": tt["t"],
                            "历史信息": tt["历史信息"],
                            "本轮病例": tt["本轮病例"],
                        }
                        for tt in case["trajectory"]
                    ],
                    ensure_ascii=False,
                )
                standard_evolution = json.dumps(
                    {
                        "t": t,
                        "病因": turn.get("病因", ""),
                        "病机": turn.get("病机", ""),
                        "病性": turn.get("病性", ""),
                        "病位": turn.get("病位", ""),
                    },
                    ensure_ascii=False,
                )
                candidate_evolution = json.dumps(
                    {
                        "t": t,
                        "病因": fields.get("病因", ""),
                        "病机": fields.get("病机", ""),
                        "病性": fields.get("病性", ""),
                        "病位": fields.get("病位", ""),
                    },
                    ensure_ascii=False,
                )
                outcome = await judge.score(
                    judge_template,
                    trajectory_text=trajectory_text,
                    standard_evolution=standard_evolution,
                    candidate_evolution=candidate_evolution,
                )
            elif spec.indicator == "10":
                outcome = await judge.score(
                    judge_template,
                    case=turn["本轮病例"],
                    history_text=turn["历史信息"],
                    pred_cause=fields.get("病因", ""),
                    pred_mechanism=fields.get("病机", ""),
                    pred_nature=fields.get("病性", ""),
                    pred_location=fields.get("病位", ""),
                    Prescription=fields.get("调方", ""),
                )
            elif spec.indicator == "11":
                outcome = await judge.score(
                    judge_template,
                    case=turn["本轮病例"],
                    prescriptions=fields.get("调方", ""),
                )
            elif spec.indicator == "12":
                # Change-point detection: skip first turn (no prior round).
                if t == 0:
                    return
                outcome = await judge.score(
                    judge_template,
                    history_text=turn["历史信息"],
                    case=turn["本轮病例"],
                    standard_change_points=json.dumps(
                        turn.get("本轮变化要点", []), ensure_ascii=False
                    ),
                    candidate_change_points=json.dumps(
                        fields.get("本轮变化要点", ""), ensure_ascii=False
                    ),
                )
            else:
                return
        except Exception as e:
            failed.append(f"{key}|stage=judge", {
                "indicator": spec.indicator, "condition": "longitudinal",
                "case_id": case_id, "t": t, "stage": "judge",
                "error": repr(e), "model": model_id,
            })
            return

        sink.append(key, {
            "indicator": spec.indicator, "condition": "longitudinal",
            "case_id": case_id, "t": t,
            "score": outcome.score, "reason": outcome.reason,
            "judge_raw": outcome.raw_text,
            "eval_time_s": time.perf_counter() - t0,
            "judge_latency_s": outcome.latency_s,
            "model": model_id,
        })

    # Indicator 7 is trajectory-level: one score per case fired on the last
    # turn. Iterating every (case, turn) and short-circuiting inside judge_one
    # wastes ~80% of the gather slots on no-ops and inflates the tqdm total.
    # For ind 7 we enqueue only the last turn per case; other indicators stay
    # per-turn.
    gen_keys: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for case in cases:
        if spec.indicator == "7":
            if case["trajectory"]:
                gen_keys.append((case, case["trajectory"][-1]))
        else:
            for turn in case["trajectory"]:
                gen_keys.append((case, turn))

    await tqdm_asyncio.gather(
        *(judge_one(c, t) for c, t in gen_keys),
        desc=f"{progress_desc}::judge",
    )


# ---- Entry point ------------------------------------------------------------


async def _run_for_model(
    cfg: AppConfig,
    model_id: str,
    ep: EndpointConfig,
    indicators: list[IndicatorSpec],
    *,
    run_dir: Path,
    limit: int | None,
) -> None:
    model_dir = run_dir / model_id
    model_dir.mkdir(parents=True, exist_ok=True)
    failed = FailureSink(model_dir / "failed.jsonl")

    async with AsyncChatClient.from_endpoint(ep, role=f"model::{model_id}") as client:
        # Lazily start judges only when needed.
        llm_judge: LLMJudge | None = None
        rm_judge: RewardModelJudge | None = None

        # Indicators 7-12 all consume the same per-turn 9-field open-gen
        # output; we generate it once into a shared sink and index it for
        # every longitudinal judge step. Keys: f"{case_id}|t={t}".
        long_gen_sink: JsonlSink | None = None
        long_gen_index: dict[str, dict[str, Any]] | None = None
        long_cases: list[dict[str, Any]] | None = None

        async def _ensure_long_setup() -> tuple[
            JsonlSink, dict[str, dict[str, Any]], list[dict[str, Any]]
        ]:
            nonlocal long_gen_sink, long_gen_index, long_cases
            if long_gen_sink is not None and long_gen_index is not None and long_cases is not None:
                return long_gen_sink, long_gen_index, long_cases
            long_cases = load_longitudinal(cfg)
            if limit is not None:
                long_cases = long_cases[:limit]
            long_gen_sink = JsonlSink(model_dir / "longitudinal__gen.jsonl")
            long_gen_index = await _ensure_longitudinal_generation(
                long_cases,
                client=client,
                gen_sink=long_gen_sink,
                failed=failed,
                model_id=model_id,
                progress_desc=f"{model_id}::longitudinal",
            )
            return long_gen_sink, long_gen_index, long_cases

        try:
            for spec in indicators:
                # Indicators 4 and 5 share the same combined-MCQ generation
                # (FINAL §1); route them to a single shared sink file so the
                # second indicator skips re-generation via resume dedup.
                if spec.judge_method == "mcq_robust":
                    sink_name = "standard__robust_mcq.jsonl"
                else:
                    sink_name = f"{spec.condition}__{spec.indicator}.jsonl"
                sink = JsonlSink(model_dir / sink_name)
                desc = f"{model_id}::{spec.indicator}"

                if spec.judge_method == "mcq":
                    cases = load_single_visit(spec.condition, cfg)
                    await _run_single_field_mcq(
                        spec, cases, client=client, sink=sink, failed=failed,
                        model_id=model_id, limit=limit, progress_desc=desc,
                    )
                elif spec.judge_method == "mcq_robust":
                    cases = load_single_visit(spec.condition, cfg)
                    await _run_robust_mcq(
                        spec, cases, client=client, sink=sink, failed=failed,
                        model_id=model_id, salt=cfg.evaluation.shuffle_salt,
                        limit=limit, progress_desc=desc,
                    )
                elif spec.judge_method == "llm_judge":
                    if llm_judge is None:
                        llm_judge = LLMJudge(cfg.judges.llm_judge)
                    if spec.stage == "single_visit":
                        cases = load_single_visit(spec.condition, cfg)
                        await _run_open_gen_with_judge(
                            spec, cases, client=client, judge=llm_judge,
                            sink=sink, failed=failed, model_id=model_id,
                            judge_template=spec.judge_template or "",
                            limit=limit, progress_desc=desc,
                        )
                    else:
                        _, gen_index, cases = await _ensure_long_setup()
                        await _run_longitudinal_judge(
                            spec, cases, judge=llm_judge,
                            judge_template=spec.judge_template or "",
                            gen_by_key=gen_index, sink=sink, failed=failed,
                            model_id=model_id, progress_desc=desc,
                        )
                elif spec.judge_method == "rm_judge":
                    if rm_judge is None:
                        rm_judge = RewardModelJudge(cfg.judges.reward_model)
                    if spec.stage == "single_visit":
                        cases = load_single_visit(spec.condition, cfg)
                        await _run_open_gen_with_judge(
                            spec, cases, client=client, judge=rm_judge,
                            sink=sink, failed=failed, model_id=model_id,
                            judge_template=spec.judge_template or "",
                            limit=limit, progress_desc=desc,
                        )
                    else:
                        _, gen_index, cases = await _ensure_long_setup()
                        await _run_longitudinal_judge(
                            spec, cases, judge=rm_judge,
                            judge_template=spec.judge_template or "",
                            gen_by_key=gen_index, sink=sink, failed=failed,
                            model_id=model_id, progress_desc=desc,
                        )
        finally:
            if llm_judge is not None:
                await llm_judge.aclose()
            if rm_judge is not None:
                await rm_judge.aclose()


async def _run_all(
    cfg: AppConfig,
    models: dict[str, EndpointConfig],
    indicators: list[IndicatorSpec],
    *,
    run_id: str,
    limit: int | None,
) -> None:
    run_dir = RESULTS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    for model_id, ep in models.items():
        await _run_for_model(
            cfg, model_id, ep, indicators, run_dir=run_dir, limit=limit
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="*", default=["all"])
    parser.add_argument("--indicators", nargs="*", default=["all"])
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit cases per indicator (for smoke tests).")
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--dry-run", action="store_true",
                        help="Resolve config + selections and exit.")
    args = parser.parse_args()

    overrides: dict[str, Any] = {}
    if args.run_id:
        overrides["run"] = {"run_id": args.run_id}
    cfg = load_config(cli_overrides=overrides or None)

    ensure_runtime_dirs()
    run_id = _resolve_run_id(cfg)
    setup_logging(
        run_id=run_id,
        console_level=cfg.run.log_level_console,
        file_level=cfg.run.log_level_file,
        redaction_patterns=cfg.redaction.patterns,
    )

    models = _select_models(cfg, args.models)
    indicators = _select_indicators(args.indicators)

    logger.info("run_id=%s models=%s indicators=%s",
                run_id, list(models.keys()), [s.indicator for s in indicators])

    if args.dry_run:
        return

    asyncio.run(_run_all(cfg, models, indicators, run_id=run_id, limit=args.limit))


if __name__ == "__main__":
    main()
