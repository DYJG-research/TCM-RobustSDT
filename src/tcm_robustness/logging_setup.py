"""Logging with judge-identity redaction.

Two sinks:
  - Console at INFO (or whatever run.log_level_console says).
  - File at DEBUG, rotated per run_id under logs/<run_id>.log.

A logging.Filter scrubs sensitive substrings (real judge model names, ports,
arbitrary tokens listed in redaction.patterns) from every record's formatted
message *and* its arguments before they reach any handler. Exceptions and
tracebacks pass through the same filter via the formatter.
"""

from __future__ import annotations

import logging
import logging.handlers
from datetime import datetime
from pathlib import Path
from typing import Iterable

from .paths import LOGS_DIR, ensure_runtime_dirs


_REDACTION_TOKEN = "[REDACTED]"


class RedactionFilter(logging.Filter):
    """Scrub sensitive substrings from log records before any handler sees them."""

    def __init__(self, patterns: Iterable[str]) -> None:
        super().__init__()
        # Sort by length desc so longer matches win (avoid partial overlap leaks).
        self._patterns = sorted({p for p in patterns if p}, key=len, reverse=True)

    def _scrub(self, text: str) -> str:
        for p in self._patterns:
            if p in text:
                text = text.replace(p, _REDACTION_TOKEN)
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        # Pre-render the message so positional/dict args don't leak past us.
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        record.msg = self._scrub(rendered)
        record.args = ()
        if record.exc_text:
            record.exc_text = self._scrub(record.exc_text)
        return True


def _resolve_run_id(run_id: str | None) -> str:
    return run_id or datetime.now().strftime("%Y%m%d-%H%M%S")


def setup_logging(
    *,
    run_id: str | None,
    console_level: str = "INFO",
    file_level: str = "DEBUG",
    redaction_patterns: Iterable[str] = (),
) -> str:
    """Configure root logger; return the resolved run_id."""
    ensure_runtime_dirs()
    resolved = _resolve_run_id(run_id)
    log_path = LOGS_DIR / f"{resolved}.log"

    root = logging.getLogger()
    # Reset previous handlers in case of repeated init within tests.
    for h in list(root.handlers):
        root.removeHandler(h)
    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    redaction = RedactionFilter(redaction_patterns)

    file_handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=20 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(getattr(logging, file_level.upper(), logging.DEBUG))
    file_handler.setFormatter(fmt)
    file_handler.addFilter(redaction)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, console_level.upper(), logging.INFO))
    console_handler.setFormatter(fmt)
    console_handler.addFilter(redaction)

    root.addHandler(file_handler)
    root.addHandler(console_handler)

    return resolved


def redact_text(text: str, patterns: Iterable[str]) -> str:
    """Scrub sensitive substrings from arbitrary text (e.g., persisted artifacts)."""
    out = text
    for p in sorted({p for p in patterns if p}, key=len, reverse=True):
        if p in out:
            out = out.replace(p, _REDACTION_TOKEN)
    return out
