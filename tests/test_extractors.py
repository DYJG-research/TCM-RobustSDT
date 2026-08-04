"""MCQ + 9-field extractor tests."""

from __future__ import annotations

from tcm_robustness.extractors import (
    LONGITUDINAL_FIELDS,
    extract_longitudinal_fields,
    extract_mcq_letter,
)


def test_mcq_with_explicit_marker():
    assert extract_mcq_letter("分析略...答案: C") == "C"


def test_mcq_picks_last_letter_token():
    assert extract_mcq_letter("我选择 A 然后再考虑了一下,最后是 D。") == "D"


def test_mcq_returns_none_when_no_letter():
    assert extract_mcq_letter("没有选项") is None


def test_longitudinal_fields_from_clean_json():
    text = """{"中医证型":"脾肾阳虚证","分析":"既往多次水肿","本轮变化要点":"水肿加重","病因":"阳虚水泛","病机":"气化失司","病性":"虚","病位":"脾肾","调方":"附子9g","方剂配伍规律":"温阳化气"}"""
    result = extract_longitudinal_fields(text)
    for f in LONGITUDINAL_FIELDS:
        assert result[f] != ""


def test_longitudinal_fields_with_fenced_block():
    text = "前言\n```json\n{\"中医证型\":\"x\"}\n```\n尾"
    result = extract_longitudinal_fields(text)
    assert result["中医证型"] == "x"
    # Other fields default to empty string but exist.
    assert "调方" in result and result["调方"] == ""
