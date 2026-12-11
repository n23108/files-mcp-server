import pytest
from pydantic import ValidationError

from models.file_models import ReadFileIn, SearchTextIn, ListFilesIn


def test_read_file_requires_path():
    with pytest.raises(ValidationError):
        ReadFileIn(path="")


def test_max_items_limit():
    with pytest.raises(ValidationError):
        ListFilesIn(max_items=5000)


def test_extension_must_start_with_dot():
    with pytest.raises(ValidationError):
        SearchTextIn(word="x", extension="txt")


def test_valid_search():
    model = SearchTextIn(word="x", extension=".md")
    assert model.max_results == 50
