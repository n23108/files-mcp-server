from __future__ import annotations

from pydantic import BaseModel, Field


class ListFilesIn(BaseModel):
    folder: str = Field(
        ".",
        description="Folder path relative to the allowed root ('.' means the root itself)."
    )
    max_items: int = Field(
        200,
        ge=1,
        le=1000,
        description="Maximum number of entries to return."
    )


class ReadFileIn(BaseModel):
    path: str = Field(
        ...,
        min_length=1,
        description="File path relative to the allowed root."
    )
    max_chars: int = Field(
        20000,
        ge=1000,
        le=200000,
        description="Maximum number of characters to return before truncation."
    )


class SearchTextIn(BaseModel):
    word: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Text to search for."
    )
    folder: str = Field(
        ".",
        description="Folder to search in, relative to the allowed root (searched recursively)."
    )
    extension: str = Field(
        ".txt",
        pattern=r"^\.[A-Za-z0-9]{1,10}$",
        description="File extension to search, including the dot (e.g. .txt, .md, .py)."
    )
    case_sensitive: bool = Field(
        False,
        description="If true: match upper/lower case exactly."
    )
    max_results: int = Field(
        50,
        ge=1,
        le=500,
        description="Maximum number of matching lines to return."
    )


class OrganizeByTypeIn(BaseModel):
    folder: str = Field(
        ".",
        description="Folder whose files will be moved into subfolders, relative to the allowed root."
    )
    dry_run: bool = Field(
        True,
        description="If true: only return the planned moves without moving anything."
    )
