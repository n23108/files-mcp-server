import shutil
from pathlib import Path
from threading import Event

import pytest

from services.file_service import MAX_REPORTED_FILES, FileService
from utils import errors


def test_list_files_folders_first(root: Path) -> None:
    svc = FileService(root)
    res = svc.list_files(".")
    assert res.ok is True
    assert res.data["items"][0]["name"] == "sub"
    assert res.data["total"] == 3


def test_list_files_truncated(root: Path) -> None:
    svc = FileService(root)
    res = svc.list_files(".", max_items=1)
    assert res.data["truncated"] is True
    assert len(res.data["items"]) == 1


def test_outside_root_blocked(root: Path) -> None:
    svc = FileService(root)
    res = svc.list_files("..")
    assert res.ok is False
    assert res.error.code == errors.OUTSIDE_ALLOWED_ROOT


def test_absolute_path_outside_root_blocked(root: Path) -> None:
    svc = FileService(root)
    res = svc.read_file(str(root.parent))
    assert res.ok is False
    assert res.error.code == errors.OUTSIDE_ALLOWED_ROOT


def test_missing_root(root: Path) -> None:
    svc = FileService(root / "nope")
    res = svc.list_files(".")
    assert res.ok is False
    assert res.error.code == errors.ROOT_NOT_CONFIGURED


def test_read_file_success(root: Path) -> None:
    svc = FileService(root)
    res = svc.read_file("notes.txt")
    assert res.ok is True
    assert "hello world" in res.data["content"]


def test_read_file_not_found(root: Path) -> None:
    svc = FileService(root)
    res = svc.read_file("missing.txt")
    assert res.ok is False
    assert res.error.code == errors.NOT_FOUND


def test_read_binary_file(root: Path) -> None:
    svc = FileService(root)
    res = svc.read_file("report.pdf")
    assert res.ok is False
    assert res.error.code == errors.NOT_A_TEXT_FILE


def test_read_file_truncated(root: Path) -> None:
    (root / "big.txt").write_text("x" * 5000, encoding="utf-8")
    res = FileService(root).read_file("big.txt", max_chars=1000)
    assert res.data["truncated"] is True


def test_search_text_recursive_case_insensitive(root: Path) -> None:
    svc = FileService(root)
    res = svc.search_text("hello")
    paths = [m["path"] for m in res.data["matches"]]
    assert res.ok is True
    assert "notes.txt" in paths
    assert "sub/deep.txt" in paths


def test_search_text_case_sensitive(root: Path) -> None:
    svc = FileService(root)
    res = svc.search_text("Hello", case_sensitive=True)
    assert [m["path"] for m in res.data["matches"]] == ["sub/deep.txt"]


def test_organize_dry_run_moves_nothing(root: Path) -> None:
    res = FileService(root).organize_by_type(".", dry_run=True)
    assert res.ok is True
    assert len(res.data["moves"]) == 2
    assert (root / "notes.txt").exists()


def test_organize_moves_files(root: Path) -> None:
    res = FileService(root).organize_by_type(".", dry_run=False)
    assert res.ok is True
    assert (root / "txt" / "notes.txt").exists()
    assert (root / "pdf" / "report.pdf").exists()
    assert (root / "sub" / "deep.txt").exists()


def test_organize_skips_existing_name(root: Path) -> None:
    (root / "txt").mkdir()
    (root / "txt" / "notes.txt").write_text("old", encoding="utf-8")
    res = FileService(root).organize_by_type(".", dry_run=False)
    assert res.data["skipped"][0]["file"] == "notes.txt"
    assert (root / "txt" / "notes.txt").read_text(encoding="utf-8") == "old"


def test_read_file_exact_limit_is_not_truncated(root: Path) -> None:
    (root / "exact.txt").write_text("x" * 1000, encoding="utf-8")
    res = FileService(root).read_file("exact.txt", max_chars=1000)
    assert res.data["truncated"] is False
    assert len(res.data["content"]) == 1000


def test_search_does_not_follow_link_outside_root(root: Path) -> None:
    (root.parent / "secret.txt").write_text("password", encoding="utf-8")
    (root / "link.txt").symlink_to(root.parent / "secret.txt")
    assert FileService(root).search_text("password").data["matches"] == []


def test_list_files_with_broken_link(root: Path) -> None:
    (root / "broken").symlink_to(root / "missing")
    res = FileService(root).list_files(".")
    item = next(i for i in res.data["items"] if i["name"] == "broken")
    assert item["type"] == "unavailable"


def test_search_extension_ignores_case(root: Path) -> None:
    (root / "UPPER.TXT").write_text("unique", encoding="utf-8")
    res = FileService(root).search_text("unique")
    assert [m["path"] for m in res.data["matches"]] == ["UPPER.TXT"]


def test_search_truncated(root: Path) -> None:
    res = FileService(root).search_text("hello", max_results=1)
    assert len(res.data["matches"]) == 1
    assert res.data["truncated"] is True


def test_organize_skips_when_target_folder_name_is_a_file(root: Path) -> None:
    (root / "txt").write_text("not a folder", encoding="utf-8")
    res = FileService(root).organize_by_type(".", dry_run=False)
    assert "notes.txt" in [s["file"] for s in res.data["skipped"]]
    assert (root / "notes.txt").exists()
    assert (root / "pdf" / "report.pdf").exists()


def test_organize_continues_after_failed_move(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real_move = shutil.move

    def move(src: Path, dest: Path) -> Path:
        if src.name == "notes.txt":
            raise PermissionError(13, "Permission denied")
        return real_move(src, dest)

    monkeypatch.setattr(shutil, "move", move)
    res = FileService(root).organize_by_type(".", dry_run=False)
    assert [s["file"] for s in res.data["skipped"]] == ["notes.txt"]
    assert [m["file"] for m in res.data["moves"]] == ["report.pdf"]


def test_list_files_on_a_file(root: Path) -> None:
    res = FileService(root).list_files("notes.txt")
    assert res.error.code == errors.NOT_A_DIRECTORY


def test_read_file_on_a_folder(root: Path) -> None:
    res = FileService(root).read_file("sub")
    assert res.error.code == errors.NOT_A_FILE


def test_read_file_permission_denied(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def deny(*args: object, **kwargs: object) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(type(root), "open", deny)
    res = FileService(root).read_file("notes.txt")
    assert res.error.code == errors.PERMISSION_DENIED
    assert res.error.hint


def test_organize_report_is_truncated(root: Path) -> None:
    for number in range(MAX_REPORTED_FILES + 1):
        (root / f"{number}.log").touch()
    res = FileService(root).organize_by_type(".")
    assert len(res.data["moves"]) == MAX_REPORTED_FILES
    assert res.data["total_moves"] == MAX_REPORTED_FILES + 3
    assert res.data["truncated"] is True


def test_cancelled_organize_moves_nothing(root: Path) -> None:
    cancelled = Event()
    cancelled.set()
    FileService(root).organize_by_type(".", dry_run=False, cancelled=cancelled)
    assert (root / "notes.txt").exists()


def test_cancelled_search_stops(root: Path) -> None:
    cancelled = Event()
    cancelled.set()
    res = FileService(root).search_text("hello", cancelled=cancelled)
    assert res.data["files_scanned"] == 0
    assert res.data["truncated"] is True
