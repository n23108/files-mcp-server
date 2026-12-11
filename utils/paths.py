from __future__ import annotations

from pathlib import Path
from typing import Optional


def resolve_inside_root(root: Path, relative: str) -> Optional[Path]:
    candidate = (root / (relative or ".")).expanduser().resolve()
    if candidate.is_relative_to(root):
        return candidate
    return None


def to_relative(root: Path, path: Path) -> str:
    rel = path.relative_to(root).as_posix()
    return rel if rel else "."


def truncate(text: str, max_chars: int) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars] + "\n... [truncated]", True
