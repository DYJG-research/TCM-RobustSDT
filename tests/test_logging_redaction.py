"""RedactionFilter must scrub sensitive substrings before any handler sees them."""

from __future__ import annotations

import logging

from tcm_robustness.logging_setup import RedactionFilter, redact_text


def test_filter_scrubs_strings(caplog):
    f = RedactionFilter(["secret-judge-name", ":18887"])
    logger = logging.getLogger("test_filter_scrubs_strings")
    logger.addFilter(f)
    logger.setLevel(logging.DEBUG)
    with caplog.at_level(logging.DEBUG, logger=logger.name):
        logger.info("calling secret-judge-name on http://host:18887/v1")
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "secret-judge-name" not in text
    assert ":18887" not in text
    assert "[REDACTED]" in text


def test_redact_text_helper():
    out = redact_text("connect http://x:11002/v1", [":11002"])
    assert ":11002" not in out
