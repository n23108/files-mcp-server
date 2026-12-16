from pathlib import Path

import pytest

from settings import DEFAULT_TIMEOUT_SECONDS, build_settings


def test_root_from_environment(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FILES_ROOT", f'"{root}"')
    assert build_settings().FILES_ROOT == root


def test_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FILES_ROOT", raising=False)
    monkeypatch.delenv("TOOL_TIMEOUT_SECONDS", raising=False)
    settings = build_settings()
    assert settings.FILES_ROOT == (Path.home() / "Documents").resolve()
    assert settings.TOOL_TIMEOUT_SECONDS == DEFAULT_TIMEOUT_SECONDS


def test_timeout_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOL_TIMEOUT_SECONDS", "2.5")
    assert build_settings().TOOL_TIMEOUT_SECONDS == 2.5


@pytest.mark.parametrize("value", ["abc", "0", "-1", "nan", "inf"])
def test_invalid_timeout(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOL_TIMEOUT_SECONDS", value)
    with pytest.raises(ValueError):
        build_settings()
