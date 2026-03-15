"""Application configuration."""

import os
from pathlib import Path

TASKS_DIR = Path(os.environ.get("TSUGITE_TASKS_DIR", "~/tasks")).expanduser()
