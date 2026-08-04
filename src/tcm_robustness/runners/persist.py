"""Per-row jsonl append with resume support.

A `JsonlSink` opens results/{run_id}/{model}/{condition}.jsonl in append
mode and offers an `already_seen(row_key)` predicate so callers can skip
items that have already landed on disk. The dedup key is whatever string
the caller chooses (e.g. f"{indicator}|{case_id}|{repeat_idx}").
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from threading import Lock

logger = logging.getLogger(__name__)


class JsonlSink:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path = path
        self._lock = Lock()
        self._seen: set[str] = set()
        if path.exists():
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    key = row.get("_key")
                    if key:
                        self._seen.add(key)
            logger.info("resume sink %s, %d rows already present", path, len(self._seen))

    def already_seen(self, key: str) -> bool:
        return key in self._seen

    def append(self, key: str, row: dict) -> None:
        payload = dict(row)
        payload["_key"] = key
        line = json.dumps(payload, ensure_ascii=False)
        with self._lock:
            if key in self._seen:
                return
            with self._path.open("a", encoding="utf-8") as f:
                f.write(line)
                f.write("\n")
            self._seen.add(key)


class FailureSink(JsonlSink):
    """Same shape, semantically separate file for non-retriable failures."""
