import pytest
from pydantic import ValidationError

from models.file_models import ListFilesIn, ReadFileIn, SearchTextIn


def test_read_file_requires_path() -> None:
    with pytest.raises(ValidationError):
        ReadFileIn(path="")


def test_max_items_limit() -> None:
    with pytest.raises(ValidationError):
        ListFilesIn(max_items=5000)


def test_extension_must_start_with_dot() -> None:
    with pytest.raises(ValidationError):
        SearchTextIn(word="x", extension="txt")


def test_valid_search() -> None:
    model = SearchTextIn(word="x", extension=".md")
    assert model.max_results == 50
