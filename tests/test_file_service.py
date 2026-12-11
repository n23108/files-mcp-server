from services.file_service import FileService
from utils import errors


def _make_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "notes.txt").write_text("hello world\nsecond line", encoding="utf-8")
    (root / "report.pdf").write_bytes(b"%PDF-1.4 \xff\xfe")
    (root / "sub").mkdir()
    (root / "sub" / "deep.txt").write_text("Hello again", encoding="utf-8")
    return root.resolve()


def test_list_files_folders_first(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.list_files(".")
    assert res.ok is True
    assert res.data["items"][0]["name"] == "sub"
    assert res.data["total"] == 3


def test_list_files_truncated(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.list_files(".", max_items=1)
    assert res.data["truncated"] is True
    assert len(res.data["items"]) == 1


def test_outside_root_blocked(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.list_files("..")
    assert res.ok is False
    assert res.error.code == errors.OUTSIDE_ALLOWED_ROOT


def test_absolute_path_outside_root_blocked(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.read_file(str(tmp_path))
    assert res.ok is False
    assert res.error.code == errors.OUTSIDE_ALLOWED_ROOT


def test_missing_root(tmp_path):
    svc = FileService((tmp_path / "nope").resolve())
    res = svc.list_files(".")
    assert res.ok is False
    assert res.error.code == errors.ROOT_NOT_CONFIGURED


def test_read_file_success(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.read_file("notes.txt")
    assert res.ok is True
    assert "hello world" in res.data["content"]


def test_read_file_not_found(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.read_file("missing.txt")
    assert res.ok is False
    assert res.error.code == errors.NOT_FOUND


def test_read_binary_file(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.read_file("report.pdf")
    assert res.ok is False
    assert res.error.code == errors.NOT_A_TEXT_FILE


def test_read_file_truncated(tmp_path):
    root = _make_root(tmp_path)
    (root / "big.txt").write_text("x" * 5000, encoding="utf-8")
    res = FileService(root).read_file("big.txt", max_chars=1000)
    assert res.data["truncated"] is True


def test_search_text_recursive_case_insensitive(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.search_text("hello")
    paths = [m["path"] for m in res.data["matches"]]
    assert res.ok is True
    assert "notes.txt" in paths
    assert "sub/deep.txt" in paths


def test_search_text_case_sensitive(tmp_path):
    svc = FileService(_make_root(tmp_path))
    res = svc.search_text("Hello", case_sensitive=True)
    assert [m["path"] for m in res.data["matches"]] == ["sub/deep.txt"]


def test_organize_dry_run_moves_nothing(tmp_path):
    root = _make_root(tmp_path)
    res = FileService(root).organize_by_type(".", dry_run=True)
    assert res.ok is True
    assert len(res.data["moves"]) == 2
    assert (root / "notes.txt").exists()


def test_organize_moves_files(tmp_path):
    root = _make_root(tmp_path)
    res = FileService(root).organize_by_type(".", dry_run=False)
    assert res.ok is True
    assert (root / "txt" / "notes.txt").exists()
    assert (root / "pdf" / "report.pdf").exists()
    assert (root / "sub" / "deep.txt").exists()


def test_organize_skips_existing_name(tmp_path):
    root = _make_root(tmp_path)
    (root / "txt").mkdir()
    (root / "txt" / "notes.txt").write_text("old", encoding="utf-8")
    res = FileService(root).organize_by_type(".", dry_run=False)
    assert res.data["skipped"][0]["file"] == "notes.txt"
    assert (root / "txt" / "notes.txt").read_text(encoding="utf-8") == "old"
