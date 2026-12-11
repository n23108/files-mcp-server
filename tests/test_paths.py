from utils.paths import resolve_inside_root, to_relative, truncate


def test_resolve_inside_root(tmp_path):
    root = tmp_path.resolve()
    assert resolve_inside_root(root, "a/b.txt") == root / "a" / "b.txt"


def test_resolve_root_itself(tmp_path):
    root = tmp_path.resolve()
    assert resolve_inside_root(root, ".") == root
    assert resolve_inside_root(root, "") == root


def test_resolve_escape_blocked(tmp_path):
    root = (tmp_path / "root").resolve()
    root.mkdir()
    assert resolve_inside_root(root, "../secret.txt") is None
    assert resolve_inside_root(root, "a/../../secret.txt") is None


def test_to_relative(tmp_path):
    root = tmp_path.resolve()
    assert to_relative(root, root) == "."
    assert to_relative(root, root / "x" / "y.txt") == "x/y.txt"


def test_truncate():
    assert truncate("abc", 10) == ("abc", False)
    text, cut = truncate("abcdef", 3)
    assert cut is True
    assert text.startswith("abc")
