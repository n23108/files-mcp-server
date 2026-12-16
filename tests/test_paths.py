from pathlib import Path

from utils.paths import resolve_inside_root, to_relative


def test_resolve_inside_root(root: Path) -> None:
    assert resolve_inside_root(root, "a/b.txt") == root / "a" / "b.txt"


def test_resolve_root_itself(root: Path) -> None:
    assert resolve_inside_root(root, ".") == root
    assert resolve_inside_root(root, "") == root


def test_resolve_escape_blocked(root: Path) -> None:
    assert resolve_inside_root(root, "../secret.txt") is None
    assert resolve_inside_root(root, "a/../../secret.txt") is None


def test_to_relative(root: Path) -> None:
    assert to_relative(root, root) == "."
    assert to_relative(root, root / "x" / "y.txt") == "x/y.txt"


def test_invalid_path_is_rejected(root: Path) -> None:
    assert resolve_inside_root(root, "a\0b") is None
