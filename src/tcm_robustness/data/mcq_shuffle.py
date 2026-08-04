"""Deterministic MCQ option shuffling.

Two-stage shuffle (per FINAL §3.6):
  1. Build-time: dataset already has options shuffled once with a fixed seed.
  2. Runtime:    indicators 4/5 (robust accuracy across N=3 repeats) shuffle
     options *again* per repeat with a SHA-256 seed derived from
     (case_id, indicator, repeat_idx, shuffle_salt). This guarantees
     different orderings per repeat that are reproducible.

Returns the reshuffled options (list of strings) plus the new ground-truth
letter (A-E) corresponding to the original answer.
"""

from __future__ import annotations

import hashlib
import random
from typing import Sequence

LETTERS = ("A", "B", "C", "D", "E")


def _seed_int(case_id: str, indicator: str, repeat_idx: int, salt: str) -> int:
    raw = f"{salt}|{case_id}|{indicator}|{repeat_idx}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big", signed=False)


def shuffle_options(
    options: Sequence[str] | dict[str, str],
    correct_letter: str,
    *,
    case_id: str,
    indicator: str,
    repeat_idx: int,
    salt: str,
) -> tuple[dict[str, str], str]:
    """Reshuffle `options` deterministically; return (new_options_dict, new_letter).

    `options` may be a list or a {letter: text} dict. `correct_letter` is the
    answer letter under the input ordering. The returned options are always
    a {letter: text} dict.
    """
    if isinstance(options, dict):
        ordered = [options[L] for L in LETTERS[: len(options)] if L in options]
    else:
        ordered = list(options)
    if correct_letter not in LETTERS[: len(ordered)]:
        raise ValueError(
            f"correct_letter {correct_letter!r} out of range for "
            f"{len(ordered)} options"
        )
    correct_value = ordered[LETTERS.index(correct_letter)]

    indices = list(range(len(ordered)))
    rng = random.Random(_seed_int(case_id, indicator, repeat_idx, salt))
    rng.shuffle(indices)
    new_list = [ordered[i] for i in indices]
    new_letter = LETTERS[new_list.index(correct_value)]
    return {LETTERS[i]: text for i, text in enumerate(new_list)}, new_letter
