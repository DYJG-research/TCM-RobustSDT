"""Configuration loader for TCM-Robustness.

Loads config/default.yaml, deep-merges config/local.yaml on top (if present),
applies a CLI override mapping last, then validates the result against
Pydantic models. API keys can be supplied either inline (`api_key`) or via
environment variable (`api_key_env`). Endpoint entries inherit
`generation_defaults`.
"""

from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .paths import CONFIG_DIR


# ---- Pydantic models ---------------------------------------------------------


class GenerationDefaults(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temperature: float = 0
    top_p: float = 1.0
    max_tokens: int = 2048
    timeout_s: float = 120
    retry_max: int = 3
    retry_backoff: float = 2.0
    disable_thinking_strategy: Literal[
        "none",
        "extra_body_enable_thinking",
        "extra_body_chat_template",
        "reasoning_effort_minimal",
    ] = "none"


class EndpointConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url: str
    model_name: str
    max_concurrency: int = 8
    response_style: Literal["plain", "reasoning_field", "think_tag_strip"] = "plain"
    disable_thinking_strategy: Literal[
        "none",
        "extra_body_enable_thinking",
        "extra_body_chat_template",
        "reasoning_effort_minimal",
    ] = "none"

    # Generation parameters (inherit from generation_defaults if omitted).
    temperature: float = 0
    top_p: float = 1.0
    max_tokens: int = 2048
    timeout_s: float = 120
    retry_max: int = 3
    retry_backoff: float = 2.0

    # Auth: either inline api_key or env-var name.
    api_key: str | None = None
    api_key_env: str | None = None

    @model_validator(mode="after")
    def _resolve_api_key(self) -> "EndpointConfig":
        if self.api_key is None and self.api_key_env:
            value = os.environ.get(self.api_key_env)
            if value:
                self.api_key = value
        # Default for local vLLM-style servers if nothing is set.
        if self.api_key is None:
            self.api_key = "EMPTY"
        return self


class JudgeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url: str
    model_name: str
    api_key: str | None = "EMPTY"
    api_key_env: str | None = None
    temperature: float = 0
    max_tokens: int = 1024
    enable_thinking: bool = False
    max_concurrency: int = 16
    timeout_s: float = 120
    retry_max: int = 3
    retry_backoff: float = 2.0

    @model_validator(mode="after")
    def _resolve_api_key(self) -> "JudgeConfig":
        if (self.api_key in (None, "EMPTY")) and self.api_key_env:
            value = os.environ.get(self.api_key_env)
            if value:
                self.api_key = value
        if self.api_key is None:
            self.api_key = "EMPTY"
        return self


class JudgesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    llm_judge: JudgeConfig
    reward_model: JudgeConfig


class SingleVisitDatasets(BaseModel):
    model_config = ConfigDict(extra="forbid")

    standard: str
    incomplete: str
    oral: str
    conflict: str


class DatasetsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    single_visit: SingleVisitDatasets
    longitudinal: str


class EvaluationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    n_repeats_robust: int = 3
    shuffle_salt: str = "tcm-robustness-v1"


class RunConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    output_dir: str = "results"
    resume: bool = True
    log_level_console: str = "INFO"
    log_level_file: str = "DEBUG"
    run_id: str | None = None


class EndpointsBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    general: dict[str, EndpointConfig] = Field(default_factory=dict)
    tcm: dict[str, EndpointConfig] = Field(default_factory=dict)

    def all(self) -> dict[str, EndpointConfig]:
        """Return a flat {model_id: EndpointConfig} mapping."""
        return {**self.general, **self.tcm}


class RedactionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patterns: list[str] = Field(default_factory=list)


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run: RunConfig
    generation_defaults: GenerationDefaults
    endpoints: EndpointsBlock
    judges: JudgesConfig
    datasets: DatasetsConfig
    evaluation: EvaluationConfig
    redaction: RedactionConfig = Field(default_factory=RedactionConfig)


# ---- Loader ------------------------------------------------------------------


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursive dict merge; override wins. Lists are replaced, not concatenated."""
    out = deepcopy(base)
    for key, value in override.items():
        if (
            key in out
            and isinstance(out[key], dict)
            and isinstance(value, dict)
        ):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = deepcopy(value)
    return out


def _apply_endpoint_inheritance(raw: dict[str, Any]) -> dict[str, Any]:
    """Inject generation_defaults into each endpoint where the endpoint is silent."""
    defaults = raw.get("generation_defaults", {}) or {}
    inheritable = {
        "temperature",
        "top_p",
        "max_tokens",
        "timeout_s",
        "retry_max",
        "retry_backoff",
        "disable_thinking_strategy",
    }
    endpoints = raw.get("endpoints", {}) or {}
    for group in ("general", "tcm"):
        group_dict = endpoints.get(group, {}) or {}
        for name, ep in group_dict.items():
            if not isinstance(ep, dict):
                continue
            for k in inheritable:
                if k not in ep and k in defaults:
                    ep[k] = defaults[k]
    return raw


def load_config(
    *,
    default_path: Path | None = None,
    local_path: Path | None = None,
    cli_overrides: dict[str, Any] | None = None,
) -> AppConfig:
    """Load and validate the full configuration.

    Resolution order: default.yaml -> local.yaml (optional) -> cli_overrides.
    """
    default_path = default_path or (CONFIG_DIR / "default.yaml")
    local_path = local_path or (CONFIG_DIR / "local.yaml")

    with default_path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    if local_path.exists():
        with local_path.open("r", encoding="utf-8") as f:
            local_raw = yaml.safe_load(f) or {}
        raw = _deep_merge(raw, local_raw)

    if cli_overrides:
        raw = _deep_merge(raw, cli_overrides)

    raw = _apply_endpoint_inheritance(raw)
    return AppConfig.model_validate(raw)
