"""Config loader: defaults inherit, local overrides, CLI overrides win."""

from __future__ import annotations

from pathlib import Path

import yaml

from tcm_robustness.config import load_config


def test_default_loads(tmp_path: Path):
    cfg = load_config(local_path=tmp_path / "absent.yaml")
    assert cfg.run.resume is True
    assert cfg.evaluation.n_repeats_robust == 3
    assert "deepseek-v4-pro" in cfg.endpoints.general
    assert cfg.endpoints.general["deepseek-v4-pro"].temperature == 0


def test_local_overrides(tmp_path: Path):
    local = tmp_path / "local.yaml"
    local.write_text(
        yaml.safe_dump(
            {"run": {"log_level_console": "WARNING"},
             "redaction": {"patterns": ["secret-token-A"]}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    cfg = load_config(local_path=local)
    assert cfg.run.log_level_console == "WARNING"
    assert "secret-token-A" in cfg.redaction.patterns


def test_cli_overrides_win(tmp_path: Path):
    cfg = load_config(
        local_path=tmp_path / "absent.yaml",
        cli_overrides={"run": {"log_level_console": "ERROR"}},
    )
    assert cfg.run.log_level_console == "ERROR"


def test_endpoint_inherits_generation_defaults(tmp_path: Path):
    cfg = load_config(local_path=tmp_path / "absent.yaml")
    deepseek = cfg.endpoints.general["deepseek-v4-pro"]
    # max_tokens not pinned per-endpoint -> should inherit from defaults.
    assert deepseek.max_tokens == cfg.generation_defaults.max_tokens
