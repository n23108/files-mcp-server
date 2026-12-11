from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from models.result import ToolResult, ErrorInfo
from utils.paths import resolve_inside_root, to_relative, truncate
from utils import errors

MAX_SEARCH_FILE_BYTES = 1_000_000


class FileService:
    def __init__(self, root: Path):
        self.root = root

    def _resolve(self, relative: str) -> tuple[Optional[Path], Optional[ToolResult]]:
        if not self.root.is_dir():
            return None, ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.ROOT_NOT_CONFIGURED,
                    message="The allowed root folder does not exist.",
                    hint="Set FILES_ROOT in .env or in the MCP config to an existing folder.",
                    details={"files_root": str(self.root)},
                ),
            )

        path = resolve_inside_root(self.root, relative)
        if path is None:
            return None, ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.OUTSIDE_ALLOWED_ROOT,
                    message="Access outside the allowed folder is not permitted.",
                    hint="Use a path relative to the allowed root, without '..'.",
                    details={"requested": relative},
                ),
            )

        if not path.exists():
            return None, ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.NOT_FOUND,
                    message="Path does not exist.",
                    hint="Call list_files to see what exists.",
                    details={"requested": relative},
                ),
            )

        return path, None

    def _permission_denied(self, relative: str, exc: Exception) -> ToolResult:
        return ToolResult(
            ok=False,
            error=ErrorInfo(
                code=errors.PERMISSION_DENIED,
                message="Permission denied.",
                details={"requested": relative, "exception": str(exc)},
            ),
        )

    def list_files(self, folder: str = ".", max_items: int = 200) -> ToolResult:
        path, err = self._resolve(folder)
        if err:
            return err

        if not path.is_dir():
            return ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.NOT_A_DIRECTORY,
                    message="Path is not a folder.",
                    hint="Use read_file for files.",
                    details={"requested": folder},
                ),
            )

        try:
            entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError as e:
            return self._permission_denied(folder, e)

        items = []
        for entry in entries[:max_items]:
            stat = entry.stat()
            items.append({
                "name": entry.name,
                "path": to_relative(self.root, entry),
                "type": "folder" if entry.is_dir() else "file",
                "size_bytes": stat.st_size if entry.is_file() else None,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            })

        return ToolResult(
            ok=True,
            data={
                "folder": to_relative(self.root, path),
                "total": len(entries),
                "items": items,
                "truncated": len(entries) > max_items,
            },
        )

    def read_file(self, path: str, max_chars: int = 20000) -> ToolResult:
        file_path, err = self._resolve(path)
        if err:
            return err

        if not file_path.is_file():
            return ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.NOT_A_FILE,
                    message="Path is not a file.",
                    hint="Use list_files for folders.",
                    details={"requested": path},
                ),
            )

        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.NOT_A_TEXT_FILE,
                    message="File is not a UTF-8 text file.",
                    hint="Only text files (txt, md, py, json, csv...) can be read.",
                    details={"requested": path},
                ),
            )
        except PermissionError as e:
            return self._permission_denied(path, e)

        content, truncated = truncate(content, max_chars)
        return ToolResult(
            ok=True,
            data={
                "path": to_relative(self.root, file_path),
                "content": content,
                "truncated": truncated,
            },
        )

    def search_text(
        self,
        word: str,
        folder: str = ".",
        extension: str = ".txt",
        case_sensitive: bool = False,
        max_results: int = 50,
    ) -> ToolResult:
        path, err = self._resolve(folder)
        if err:
            return err

        if not path.is_dir():
            return ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.NOT_A_DIRECTORY,
                    message="Path is not a folder.",
                    details={"requested": folder},
                ),
            )

        needle = word if case_sensitive else word.lower()
        matches = []
        files_scanned = 0
        truncated = False

        for file in sorted(path.rglob(f"*{extension}")):
            if not file.is_file() or file.stat().st_size > MAX_SEARCH_FILE_BYTES:
                continue
            try:
                lines = file.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, PermissionError):
                continue

            files_scanned += 1
            for number, line in enumerate(lines, start=1):
                haystack = line if case_sensitive else line.lower()
                if needle in haystack:
                    if len(matches) >= max_results:
                        truncated = True
                        break
                    matches.append({
                        "path": to_relative(self.root, file),
                        "line": number,
                        "text": line.strip()[:300],
                    })
            if truncated:
                break

        return ToolResult(
            ok=True,
            data={
                "word": word,
                "files_scanned": files_scanned,
                "matches": matches,
                "truncated": truncated,
            },
        )

    def organize_by_type(self, folder: str = ".", dry_run: bool = True) -> ToolResult:
        path, err = self._resolve(folder)
        if err:
            return err

        if not path.is_dir():
            return ToolResult(
                ok=False,
                error=ErrorInfo(
                    code=errors.NOT_A_DIRECTORY,
                    message="Path is not a folder.",
                    details={"requested": folder},
                ),
            )

        planned = []
        skipped = []
        for file in sorted(path.iterdir()):
            if not file.is_file() or file.name.startswith("."):
                continue
            ext = file.suffix.lstrip(".").lower() or "no_extension"
            dest = path / ext / file.name
            if dest.exists():
                skipped.append({"file": file.name, "reason": "A file with the same name already exists in the target folder."})
                continue
            planned.append({"file": file.name, "to": to_relative(self.root, dest), "_src": file, "_dest": dest})

        if not dry_run:
            try:
                for move in planned:
                    move["_dest"].parent.mkdir(exist_ok=True)
                    shutil.move(str(move["_src"]), str(move["_dest"]))
            except PermissionError as e:
                return self._permission_denied(folder, e)

        moves = [{"file": m["file"], "to": m["to"]} for m in planned]
        return ToolResult(
            ok=True,
            data={
                "folder": to_relative(self.root, path),
                "dry_run": dry_run,
                "moves": moves,
                "skipped": skipped,
                "message": "Planned moves only, nothing was moved." if dry_run else f"Moved {len(moves)} files.",
            },
        )
