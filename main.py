from __future__ import annotations

import asyncio
import logging
import sys

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from models.file_models import ListFilesIn, ReadFileIn, SearchTextIn, OrganizeByTypeIn
from models.result import ToolResult, ErrorInfo
from services.file_service import FileService
from settings import build_settings, get_default_env_path
from utils import errors

logging.basicConfig(stream=sys.stderr, level=logging.INFO)

load_dotenv(dotenv_path=get_default_env_path(), override=False)
settings = build_settings()
logging.info("files-mcp-server root: %s", settings.FILES_ROOT)

mcp = FastMCP("files-mcp-server")

files = FileService(root=settings.FILES_ROOT)


def _invalid_input(exc: ValidationError) -> dict:
    return ToolResult(
        ok=False,
        error=ErrorInfo(
            code=errors.INVALID_INPUT,
            message="Input validation failed.",
            hint="Check the parameter constraints in the tool description.",
            details={
                "errors": [
                    {"field": ".".join(str(part) for part in e["loc"]), "message": e["msg"]}
                    for e in exc.errors()
                ]
            },
        ),
    ).model_dump()


@mcp.tool(description="""
List files and subfolders inside a folder within the allowed root.

Use when:
- You need to see what exists in a folder before reading, searching or organizing.
- The user asks what is in a folder, or which files are the largest / newest.

Inputs:
- folder: path relative to the allowed root ('.' = the root itself)
- max_items: maximum number of entries to return

Returns (ToolResult):
- ok=true: data.items (name, path, type, size_bytes, modified), data.total, data.truncated
- ok=false: error.code (not_found / not_a_directory / outside_allowed_root) + hint
""")
async def list_files(folder: str = ".", max_items: int = 200) -> dict:
    try:
        _ = ListFilesIn(folder=folder, max_items=max_items)
    except ValidationError as e:
        return _invalid_input(e)
    res = await asyncio.to_thread(files.list_files, folder, max_items)
    return res.model_dump()


@mcp.tool(description="""
Read the content of a UTF-8 text file within the allowed root.

Use when:
- You need the actual content of a file (txt, md, py, json, csv...).
- After list_files or search_text pointed you to a specific file.

Inputs:
- path: file path relative to the allowed root
- max_chars: truncate long files to avoid huge responses

Returns (ToolResult):
- ok=true: data.content + data.truncated flag
- ok=false: error.code (not_found / not_a_file / not_a_text_file / outside_allowed_root)
""")
async def read_file(path: str, max_chars: int = 20000) -> dict:
    try:
        _ = ReadFileIn(path=path, max_chars=max_chars)
    except ValidationError as e:
        return _invalid_input(e)
    res = await asyncio.to_thread(files.read_file, path, max_chars)
    return res.model_dump()


@mcp.tool(description="""
Search for text inside files of one extension, recursively, within the allowed root.

Use when:
- The user asks where something is written, or which files mention a word.
- You do not know which file to read yet.

Inputs:
- word: text to search for
- folder: folder to search in, relative to the allowed root
- extension: file extension including the dot (e.g. .txt, .md, .py)
- case_sensitive: match case exactly (default false)
- max_results: maximum number of matching lines

Notes:
- Files larger than 1MB and non-text files are skipped.

Returns (ToolResult):
- ok=true: data.matches (path, line, text), data.files_scanned, data.truncated
- ok=false: error.code + hint
""")
async def search_text(
    word: str,
    folder: str = ".",
    extension: str = ".txt",
    case_sensitive: bool = False,
    max_results: int = 50,
) -> dict:
    try:
        _ = SearchTextIn(word=word, folder=folder, extension=extension, case_sensitive=case_sensitive, max_results=max_results)
    except ValidationError as e:
        return _invalid_input(e)
    res = await asyncio.to_thread(files.search_text, word, folder, extension, case_sensitive, max_results)
    return res.model_dump()


@mcp.tool(description="""
Organize files in a folder into subfolders by file extension (e.g. pdf/, docx/, jpg/).

Use when:
- The user asks to tidy up or sort a messy folder (such as Downloads).

Behavior:
- dry_run=true (default): only returns the planned moves. Nothing is moved.
- dry_run=false: actually moves the files. Show the user the plan first and run with
  dry_run=false only after the user confirms.
- Files whose name already exists in the target subfolder are skipped, never overwritten.
- Hidden files (starting with '.') and subfolders are left in place.

Returns (ToolResult):
- ok=true: data.moves (file, to), data.skipped, data.dry_run
- ok=false: error.code + hint
""")
async def organize_by_type(folder: str = ".", dry_run: bool = True) -> dict:
    try:
        _ = OrganizeByTypeIn(folder=folder, dry_run=dry_run)
    except ValidationError as e:
        return _invalid_input(e)
    res = await asyncio.to_thread(files.organize_by_type, folder, dry_run)
    return res.model_dump()


if __name__ == "__main__":
    mcp.run()
