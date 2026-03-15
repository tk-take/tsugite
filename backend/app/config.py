"""Application configuration."""

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

TASKS_DIR = Path(
    os.environ.get("TSUGITE_TASKS_DIR", str(_PROJECT_ROOT / "taskbase" / "tasks"))
).expanduser()
TASKBASE_DIR = Path(
    os.environ.get("TSUGITE_TASKBASE_DIR", str(_PROJECT_ROOT / "taskbase"))
).expanduser()
