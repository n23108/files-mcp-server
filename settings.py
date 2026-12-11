from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def get_default_env_path() -> Path:
    return Path(__file__).with_name(".env")


def _get_env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.environ.get(name, default)
    if value is None:
        return None
    return str(value).strip().strip('"').strip("'")


@dataclass(frozen=True)
class Settings:
    FILES_ROOT: Path


def build_settings() -> Settings:
    root_raw = _get_env("FILES_ROOT")
    root = Path(root_raw) if root_raw else Path.home() / "Documents"
    return Settings(FILES_ROOT=root.expanduser().resolve())
