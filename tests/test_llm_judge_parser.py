"""Lock down the LLM-judge response parser.

Regression tests for two real failures observed in smoke run 20260614-185654:
  1. Judge replies that embed example JSON inside <think>...</think> used to
     defeat a greedy {[\\s\\S]*} regex, returning score=null even though the
     final verdict JSON was present.
  2. Replies that begin with a stray </think> closing tag (vLLM Qwen3 can
     emit this when content starts mid-stream) must not break parsing.
"""

from __future__ import annotations

from tcm_robustness.judges.llm_judge import _parse_judge_payload


def test_extracts_final_json_after_think_block_with_inner_json():
    raw = (
        "需要评估病机演化\n\n要点①…要点②…\n"
        "{\n  \"分数\": 0.85,\n  \"理由\": \"草稿\"\n}\n"
        "</think>\n\n"
        "{\n  \"分数\": 0.92,\n  \"理由\": \"最终判决\"\n}"
    )
    score, reason = _parse_judge_payload(raw)
    assert score == 0.92
    assert reason == "最终判决"


def test_handles_full_think_block_then_verdict():
    raw = (
        "<think>逐条核对要点①…\n"
        "{\"分数\": 0.5, \"理由\": \"示例\"}\n"
        "结论倾向高分</think>\n\n"
        "{\"分数\": 0.95, \"理由\": \"高度自洽\"}"
    )
    score, reason = _parse_judge_payload(raw)
    assert score == 0.95
    assert reason == "高度自洽"


def test_plain_json_no_think_still_parses():
    raw = '{"分数": 0.7, "理由": "ok"}'
    score, reason = _parse_judge_payload(raw)
    assert score == 0.7
    assert reason == "ok"


def test_returns_none_when_no_json_at_all():
    score, reason = _parse_judge_payload("纯文本没有 JSON")
    assert score is None
    assert reason == "纯文本没有 JSON"


def test_braces_inside_strings_dont_confuse_depth_tracker():
    raw = '{"分数": 0.4, "理由": "句中含 { 和 } 字符"}'
    score, reason = _parse_judge_payload(raw)
    assert score == 0.4
    assert reason == "句中含 { 和 } 字符"
