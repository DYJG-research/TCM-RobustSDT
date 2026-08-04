"""Robust accuracy across N repeats (indicators 4 and 5).

For each question q with N predictions {p_1, ..., p_N} and gold g:

    Acc_q  = #{ i : p_i == g } / N
    Stab_q = max_v #{ i : p_i == v } / N
    S_q    = Acc_q * Stab_q

Question-level S_q for N=3 lies in the discrete set:
    {0, 1/9, 2/9, 4/9, 1}  ≈  {0.00, 0.11, 0.22, 0.44, 1.00}.

Robust accuracy at the dataset level is the mean of S_q.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence


def question_robust_score(predictions: Sequence[str | None], gold: str) -> float:
    """Compute S_q = Acc_q * Stab_q for one question."""
    if not predictions:
        return 0.0
    n = len(predictions)
    g = gold.strip().upper() if gold else ""
    norm = [p.strip().upper() if p else "" for p in predictions]
    acc = sum(1 for p in norm if p == g) / n
    counts = Counter(p for p in norm if p)
    stab = (max(counts.values()) / n) if counts else 0.0
    return acc * stab


def robust_accuracy(
    predictions_per_q: Sequence[Sequence[str | None]],
    golds: Sequence[str],
) -> float:
    """Mean of S_q across questions."""
    if len(predictions_per_q) != len(golds):
        raise ValueError("predictions_per_q and golds must have the same length")
    if not golds:
        return 0.0
    return sum(
        question_robust_score(p, g) for p, g in zip(predictions_per_q, golds)
    ) / len(golds)
