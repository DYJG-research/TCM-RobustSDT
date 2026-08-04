"""Project root anchor.

PROJECT_ROOT is resolved from this file's location, so the project directory
can be renamed or moved without breaking any path resolution. All other paths
are derived from PROJECT_ROOT.
"""

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

CONFIG_DIR: Path = PROJECT_ROOT / "config"
DATA_DIR: Path = PROJECT_ROOT / "data"
PROMPTS_DIR: Path = PROJECT_ROOT / "prompts"
PROMPTS_MD_DIR: Path = PROMPTS_DIR / "markdown"
PROMPTS_J2_DIR: Path = PROMPTS_DIR / "templates"
RESULTS_DIR: Path = PROJECT_ROOT / "results"
LOGS_DIR: Path = PROJECT_ROOT / "logs"
PROBE_DIR: Path = PROJECT_ROOT / "probe"


def ensure_runtime_dirs() -> None:
    """Create runtime output directories on first use."""
    for d in (RESULTS_DIR, LOGS_DIR, PROBE_DIR):
        d.mkdir(parents=True, exist_ok=True)
