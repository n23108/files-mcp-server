from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 30.0


def get_default_env_path() -> Path:
    return Path(__file__).with_name(".env")


def _get_env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    if value is None:
        return None
    return value.strip().strip('"').strip("'")


def _get_timeout() -> float:
    raw = _get_env("TOOL_TIMEOUT_SECONDS")
    if not raw:
        return DEFAULT_TIMEOUT_SECONDS
    try:
        seconds = float(raw)
    except ValueError:
        seconds = math.nan
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"TOOL_TIMEOUT_SECONDS must be a positive number, got {raw!r}")
    return seconds


@dataclass(frozen=True)
class Settings:
    FILES_ROOT: Path
    TOOL_TIMEOUT_SECONDS: float


def build_settings() -> Settings:
    root_raw = _get_env("FILES_ROOT")
    root = Path(root_raw) if root_raw else Path.home() / "Documents"
    return Settings(
        FILES_ROOT=root.expanduser().resolve(),
        TOOL_TIMEOUT_SECONDS=_get_timeout(),
    )
