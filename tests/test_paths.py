"""PROJECT_ROOT must resolve from the package's own __file__, not CWD."""

from __future__ import annotations

from pathlib import Path

from tcm_robustness import paths


def test_project_root_resolves_to_repo_root():
    expected = Path(paths.__file__).resolve().parents[2]
    assert paths.PROJECT_ROOT == expected


def test_derived_paths_are_under_project_root():
    for p in (
        paths.CONFIG_DIR,
        paths.DATA_DIR,
        paths.PROMPTS_DIR,
        paths.PROMPTS_J2_DIR,
        paths.RESULTS_DIR,
        paths.LOGS_DIR,
        paths.PROBE_DIR,
    ):
        assert paths.PROJECT_ROOT in p.parents or p == paths.PROJECT_ROOT
