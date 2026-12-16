from __future__ import annotations

import shutil
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from threading import Event

from models.result import ErrorInfo, ToolResult
from utils import errors
from utils.paths import is_inside_root, resolve_inside_root, to_relative

MAX_SEARCH_FILE_BYTES = 1_000_000
MAX_MATCH_LINE_CHARS = 300
MAX_REPORTED_FILES = 200
NO_EXTENSION_FOLDER = "no_extension"


def _failure(code: str, message: str, hint: str | None = None, **details: str) -> ToolResult:
    return ToolResult(
        ok=False,
        error=ErrorInfo(code=code, message=message, hint=hint, details=details),
    )


class FileService:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _resolve(self, relative: str) -> tuple[Path | None, ToolResult | None]:
        if not self.root.is_dir():
            return None, _failure(
                errors.ROOT_NOT_CONFIGURED,
                "The allowed root folder does not exist.",
                "Set FILES_ROOT in .env or in the MCP config to an existing folder.",
                files_root=str(self.root),
            )

        path = resolve_inside_root(self.root, relative)
        if path is None:
            return None, _failure(
                errors.OUTSIDE_ALLOWED_ROOT,
                "Access outside the allowed folder is not permitted.",
                "Use a path relative to the allowed root, without '..'.",
                requested=relative,
            )

        if not path.exists():
            return None, _failure(
                errors.NOT_FOUND,
                "Path does not exist.",
                "Call list_files to see what exists.",
                requested=relative,
            )

        return path, None

    def _resolve_folder(self, relative: str) -> tuple[Path | None, ToolResult | None]:
        path, err = self._resolve(relative)
        if err:
            return None, err
        if not path.is_dir():
            return None, _failure(
                errors.NOT_A_DIRECTORY,
                "Path is not a folder.",
                "Use read_file for files.",
                requested=relative,
            )
        return path, None

    def _permission_denied(self, relative: str) -> ToolResult:
        return _failure(
            errors.PERMISSION_DENIED,
            "Permission denied.",
            "Check the file permissions, or choose another path.",
            requested=relative,
        )

    def _describe_entry(self, entry: Path) -> dict:
        item = {
            "name": entry.name,
            "path": to_relative(self.root, entry),
            "type": "unavailable",
            "size_bytes": None,
            "modified": None,
        }
        if not is_inside_root(self.root, entry):
            return item
        try:
            stat = entry.stat()
        except OSError:
            return item

        is_folder = entry.is_dir()
        item["type"] = "folder" if is_folder else "file"
        item["size_bytes"] = None if is_folder else stat.st_size
        item["modified"] = datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds")
        return item

    def list_files(self, folder: str = ".", max_items: int = 200) -> ToolResult:
        path, err = self._resolve_folder(folder)
        if err:
            return err

        try:
            entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            return self._permission_denied(folder)

        return ToolResult(
            ok=True,
            data={
                "folder": to_relative(self.root, path),
                "total": len(entries),
                "items": [self._describe_entry(entry) for entry in entries[:max_items]],
                "truncated": len(entries) > max_items,
            },
        )

    def read_file(self, path: str, max_chars: int = 20000) -> ToolResult:
        file_path, err = self._resolve(path)
        if err:
            return err

        if not file_path.is_file():
            return _failure(
                errors.NOT_A_FILE,
                "Path is not a file.",
                "Use list_files for folders.",
                requested=path,
            )

        try:
            with file_path.open(encoding="utf-8") as stream:
                content = stream.read(max_chars + 1)
        except UnicodeDecodeError:
            return _failure(
                errors.NOT_A_TEXT_FILE,
                "File is not a UTF-8 text file.",
                "Only text files (txt, md, py, json, csv...) can be read.",
                requested=path,
            )
        except PermissionError:
            return self._permission_denied(path)

        return ToolResult(
            ok=True,
            data={
                "path": to_relative(self.root, file_path),
                "content": content[:max_chars],
                "truncated": len(content) > max_chars,
            },
        )

    def _read_searchable_lines(self, file: Path, extension: str) -> list[str] | None:
        if file.suffix.lower() != extension.lower() or not is_inside_root(self.root, file):
            return None
        try:
            if not file.is_file() or file.stat().st_size > MAX_SEARCH_FILE_BYTES:
                return None
            return file.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            return None

    def _walk(self, folder: Path, cancelled: Event) -> list[Path]:
        found: list[Path] = []
        for path in folder.rglob("*"):
            if cancelled.is_set():
                break
            found.append(path)
        return sorted(found)

    def search_text(
        self,
        word: str,
        folder: str = ".",
        extension: str = ".txt",
        case_sensitive: bool = False,
        max_results: int = 50,
        cancelled: Event | None = None,
    ) -> ToolResult:
        path, err = self._resolve_folder(folder)
        if err:
            return err

        cancelled = cancelled or Event()
        needle = word if case_sensitive else word.lower()
        matches: list[dict] = []
        files_scanned = 0

        def result(truncated: bool) -> ToolResult:
            return ToolResult(
                ok=True,
                data={
                    "word": word,
                    "files_scanned": files_scanned,
                    "matches": matches,
                    "truncated": truncated,
                },
            )

        for file in self._walk(path, cancelled):
            if cancelled.is_set():
                return result(truncated=True)
            lines = self._read_searchable_lines(file, extension)
            if lines is None:
                continue

            files_scanned += 1
            for number, line in enumerate(lines, start=1):
                haystack = line if case_sensitive else line.lower()
                if needle not in haystack:
                    continue
                if len(matches) >= max_results:
                    return result(truncated=True)
                matches.append({
                    "path": to_relative(self.root, file),
                    "line": number,
                    "text": line.strip()[:MAX_MATCH_LINE_CHARS],
                })

        return result(truncated=cancelled.is_set())

    def _files_to_organize(self, folder: Path) -> Iterator[tuple[Path, Path]]:
        for file in sorted(folder.iterdir()):
            if file.name.startswith(".") or file.is_symlink() or not file.is_file():
                continue
            subfolder = file.suffix.lstrip(".").lower() or NO_EXTENSION_FOLDER
            yield file, folder / subfolder / file.name

    def _skip_reason(self, dest: Path) -> str | None:
        target = dest.parent
        if not is_inside_root(self.root, target):
            return "The target folder points outside the allowed root."
        if target.exists() and not target.is_dir():
            return "A file with the name of the target folder already exists."
        if dest.exists():
            return "A file with the same name already exists in the target folder."
        return None

    def organize_by_type(
        self,
        folder: str = ".",
        dry_run: bool = True,
        cancelled: Event | None = None,
    ) -> ToolResult:
        path, err = self._resolve_folder(folder)
        if err:
            return err

        try:
            candidates = list(self._files_to_organize(path))
        except PermissionError:
            return self._permission_denied(folder)

        cancelled = cancelled or Event()
        moves: list[dict] = []
        skipped: list[dict] = []
        for file, dest in candidates:
            if cancelled.is_set():
                break
            reason = self._skip_reason(dest)
            if reason is None and not dry_run:
                try:
                    dest.parent.mkdir(exist_ok=True)
                    shutil.move(file, dest)
                except OSError as e:
                    reason = f"Could not move the file: {e.strerror or type(e).__name__}."

            if reason:
                skipped.append({"file": file.name, "reason": reason})
            else:
                moves.append({"file": file.name, "to": to_relative(self.root, dest)})

        return ToolResult(
            ok=True,
            data={
                "folder": to_relative(self.root, path),
                "dry_run": dry_run,
                "moves": moves[:MAX_REPORTED_FILES],
                "total_moves": len(moves),
                "skipped": skipped[:MAX_REPORTED_FILES],
                "total_skipped": len(skipped),
                "truncated": max(len(moves), len(skipped)) > MAX_REPORTED_FILES,
                "message": (
                    "Planned moves only, nothing was moved."
                    if dry_run
                    else f"Moved {len(moves)} files."
                ),
            },
        )
