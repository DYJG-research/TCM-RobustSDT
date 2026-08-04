"""Deterministic SHA-256 shuffle tests."""

from __future__ import annotations

from tcm_robustness.data.mcq_shuffle import shuffle_options


def test_shuffle_is_deterministic():
    opts = {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e"}
    a1, l1 = shuffle_options(opts, "C", case_id="case1", indicator="4:证型", repeat_idx=0, salt="salt-x")
    a2, l2 = shuffle_options(opts, "C", case_id="case1", indicator="4:证型", repeat_idx=0, salt="salt-x")
    assert a1 == a2 and l1 == l2


def test_different_repeats_produce_different_orderings():
    opts = {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e"}
    seen = set()
    for r in range(3):
        result, _ = shuffle_options(
            opts, "A", case_id="case1", indicator="4:证型", repeat_idx=r, salt="salt-x"
        )
        seen.add(tuple(result.items()))
    assert len(seen) >= 2  # at least one repeat differs


def test_correct_letter_tracks_value():
    opts = {"A": "alpha", "B": "beta", "C": "gamma", "D": "delta", "E": "epsilon"}
    new_opts, new_letter = shuffle_options(
        opts, "C", case_id="case42", indicator="5:病机", repeat_idx=2, salt="salt-y"
    )
    assert new_opts[new_letter] == "gamma"


def test_accepts_list_input():
    new_opts, new_letter = shuffle_options(
        ["a", "b", "c", "d", "e"], "B",
        case_id="c", indicator="i", repeat_idx=0, salt="s",
    )
    assert new_opts[new_letter] == "b"
