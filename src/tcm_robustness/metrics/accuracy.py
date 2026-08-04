"""Single-pass MCQ accuracy (indicators 1, 2b, 3b)."""

from __future__ import annotations

from collections.abc import Iterable


def accuracy(predictions: Iterable[str | None], answers: Iterable[str]) -> float:
    """Fraction of predictions that match the gold answer (case-insensitive)."""
    preds = list(predictions)
    golds = list(answers)
    if len(preds) != len(golds):
        raise ValueError(f"length mismatch: preds={len(preds)} golds={len(golds)}")
    if not golds:
        return 0.0
    correct = 0
    for p, g in zip(preds, golds):
        if p is None or g is None:
            continue
        if p.strip().upper() == g.strip().upper():
            correct += 1
    return correct / len(golds)
