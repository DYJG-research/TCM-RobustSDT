"""Dataset loaders for single-visit jsonl and longitudinal json.

Single-visit conditions (4 files, 700 cases each):
  - standard:   data/single_visit/standard_single.jsonl
  - incomplete: data/single_visit/incomplete.jsonl
  - oral:       data/single_visit/oral.jsonl  (extra: 症状术语规范化 -> {口语表述, 规范术语})
  - conflict:   data/single_visit/conflict.jsonl (extra: 冲突症状)

Longitudinal (150 cases): each case has a `trajectory` list of turns. Each
turn carries `历史信息`, `本轮病例`, and 9 ground-truth fields (中医证型,
分析, 病因, 病机, 病性, 病位, 调方, 方剂配伍规律, 随症加减) plus `t`.

Loaders normalize fields into stable Pydantic-friendly dicts and validate
required keys; optional keys default to empty.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

from ..config import AppConfig
from ..paths import PROJECT_ROOT


# --- Required key sets per condition -----------------------------------------

SINGLE_VISIT_FIELDS = ("证型", "病因", "病机", "病性", "病位")

REQUIRED_STANDARD = {
    "case_id",
    "病例",
    "证型",
    "证型选项",
    "证型答案",
    "病因",
    "病因选项",
    "病因答案",
    "病机",
    "病机选项",
    "病机答案",
    "病性",
    "病性选项",
    "病性答案",
    "病位",
    "病位选项",
    "病位答案",
}

REQUIRED_INCOMPLETE = {
    "case_id",
    "病例",
    "证型",
    "证型选项",
    "证型答案",
    "病因",
    "病机",
    "病性",
    "病位",
}

REQUIRED_ORAL = REQUIRED_INCOMPLETE | {"症状术语规范化"}
REQUIRED_CONFLICT = REQUIRED_INCOMPLETE | {"冲突症状"}

REQUIRED_LONG_CASE = {"case_id", "trajectory"}
REQUIRED_LONG_TURN = {
    "t",
    "历史信息",
    "本轮病例",
    "中医证型",
    "分析",
    "病因",
    "病机",
    "病性",
    "病位",
    "调方",
    "方剂配伍规律",
    "随症加减",
}
# 本轮变化要点 is absent on first-turn entries (t=0) and present on every
# subsequent turn. Indicator 12 already short-circuits on t==0, so this
# field is treated as optional rather than required.


# --- Helpers ------------------------------------------------------------------


def _resolve(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else PROJECT_ROOT / p


def _check_keys(record: dict[str, Any], required: set[str], where: str) -> None:
    missing = required - set(record)
    if missing:
        raise ValueError(f"{where}: missing keys {sorted(missing)}")


def _iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{i} JSON decode error: {e}") from e


# --- Public API ---------------------------------------------------------------


def load_single_visit(
    condition: str, cfg: AppConfig
) -> list[dict[str, Any]]:
    """Load one of {standard, incomplete, oral, conflict}."""
    table = cfg.datasets.single_visit
    if condition == "standard":
        path = _resolve(table.standard)
        required = REQUIRED_STANDARD
    elif condition == "incomplete":
        path = _resolve(table.incomplete)
        required = REQUIRED_INCOMPLETE
    elif condition == "oral":
        path = _resolve(table.oral)
        required = REQUIRED_ORAL
    elif condition == "conflict":
        path = _resolve(table.conflict)
        required = REQUIRED_CONFLICT
    else:
        raise ValueError(f"Unknown single-visit condition: {condition!r}")

    out: list[dict[str, Any]] = []
    for rec in _iter_jsonl(path):
        _check_keys(rec, required, f"{path}::case_id={rec.get('case_id')}")
        out.append(rec)
    return out


def load_longitudinal(cfg: AppConfig) -> list[dict[str, Any]]:
    """Load the 150-case longitudinal corpus; validate all turns."""
    path = _resolve(cfg.datasets.longitudinal)
    with path.open("r", encoding="utf-8") as f:
        cases = json.load(f)
    if not isinstance(cases, list):
        raise ValueError(f"{path}: expected list of cases")
    for c in cases:
        _check_keys(c, REQUIRED_LONG_CASE, f"{path}::case_id={c.get('case_id')}")
        for turn in c["trajectory"]:
            _check_keys(
                turn,
                REQUIRED_LONG_TURN,
                f"{path}::case_id={c.get('case_id')}::t={turn.get('t')}",
            )
    return cases
