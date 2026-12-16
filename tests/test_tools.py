import asyncio
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest

import main
from models.result import ToolResult
from services.file_service import FileService
from utils import errors


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Mock:
    fake = Mock(spec=FileService)
    for name in ("list_files", "read_file", "search_text", "organize_by_type"):
        getattr(fake, name).__name__ = name
        getattr(fake, name).return_value = ToolResult(ok=True)
    monkeypatch.setattr(main, "files", fake)
    return fake


def test_all_tools_are_registered() -> None:
    tools = {tool.name: tool for tool in asyncio.run(main.mcp.list_tools())}
    assert set(tools) == {"list_files", "read_file", "search_text", "organize_by_type"}
    assert all(tool.description for tool in tools.values())
    assert tools["read_file"].annotations.readOnlyHint is True
    assert tools["organize_by_type"].annotations.readOnlyHint is False


def test_read_file_tool(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "files", FileService(root))
    res = asyncio.run(main.read_file("notes.txt"))
    assert res["ok"] is True
    assert "hello world" in res["data"]["content"]


def test_search_text_tool_passes_arguments(service: Mock) -> None:
    asyncio.run(main.search_text("hello", extension=".md", max_results=5))
    arguments = service.search_text.call_args.kwargs
    assert arguments["word"] == "hello"
    assert arguments["extension"] == ".md"
    assert arguments["max_results"] == 5


def test_organize_tool_is_dry_run_by_default(service: Mock) -> None:
    asyncio.run(main.organize_by_type())
    assert service.organize_by_type.call_args.kwargs["dry_run"] is True


def test_invalid_input_never_reaches_the_service(service: Mock) -> None:
    res = asyncio.run(main.list_files(max_items=0))
    assert res["error"]["code"] == errors.INVALID_INPUT
    assert res["error"]["details"]["errors"][0]["field"] == "max_items"
    service.list_files.assert_not_called()


def test_unexpected_failure_returns_internal_error(service: Mock) -> None:
    service.list_files.side_effect = RuntimeError("boom")
    res = asyncio.run(main.list_files())
    assert res["error"]["code"] == errors.INTERNAL_ERROR


def test_timeout_cancels_the_operation(service: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    stopped = Event()

    def slow_search(cancelled: Event, **arguments: object) -> ToolResult:
        if cancelled.wait(timeout=5):
            stopped.set()
        return ToolResult(ok=True)

    service.search_text.side_effect = slow_search
    monkeypatch.setattr(main, "settings", replace(main.settings, TOOL_TIMEOUT_SECONDS=0.05))
    res = asyncio.run(main.search_text("hello"))
    assert res["error"]["code"] == errors.TIMEOUT
    assert res["error"]["hint"]
    assert stopped.wait(timeout=5)
