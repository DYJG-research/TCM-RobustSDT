"""JsonlSink resume + dedup behavior."""

from __future__ import annotations

import json
from pathlib import Path

from tcm_robustness.runners.persist import JsonlSink


def test_jsonl_sink_skips_seen_keys(tmp_path: Path):
    p = tmp_path / "out.jsonl"
    s = JsonlSink(p)
    assert not s.already_seen("k1")
    s.append("k1", {"x": 1})
    s.append("k2", {"x": 2})
    assert s.already_seen("k1")

    # Re-open with the same path -> existing keys should be loaded.
    s2 = JsonlSink(p)
    assert s2.already_seen("k1")
    assert s2.already_seen("k2")
    assert not s2.already_seen("k3")

    rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line]
    assert len(rows) == 2
    assert all("_key" in r for r in rows)
