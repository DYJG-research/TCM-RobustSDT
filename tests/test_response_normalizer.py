"""All three response styles produce the right final-answer string."""

from __future__ import annotations

from tcm_robustness.extractors import normalize_response


def _resp(content: str, **extra) -> dict:
    msg = {"role": "assistant", "content": content}
    msg.update(extra)
    return {"choices": [{"message": msg}]}


def test_plain():
    out = normalize_response(_resp("answer is C"), "plain")
    assert out == "answer is C"


def test_reasoning_field_drops_reasoning():
    resp = _resp("final answer", reasoning_content="long chain of thought")
    out = normalize_response(resp, "reasoning_field")
    assert out == "final answer"
    assert "chain of thought" not in out


def test_think_tag_strip_removes_block():
    out = normalize_response(_resp("<think>thinking...</think>final answer"), "think_tag_strip")
    assert out == "final answer"


def test_think_tag_strip_handles_marked_format():
    text = "**思考**: I need to think.\n**回答**: 答案: A"
    out = normalize_response(_resp(text), "think_tag_strip")
    assert "答案: A" in out
    assert "思考" not in out
