from __future__ import annotations

from pathlib import Path


def resolve_inside_root(root: Path, relative: str) -> Path | None:
    if "\0" in relative:
        return None
    try:
        candidate = (root / (relative or ".")).resolve()
    except (OSError, ValueError, RuntimeError):
        return None
    return candidate if candidate.is_relative_to(root) else None


def is_inside_root(root: Path, path: Path) -> bool:
    return resolve_inside_root(root, str(path)) is not None


def to_relative(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()
