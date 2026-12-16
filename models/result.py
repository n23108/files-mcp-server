from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorInfo(BaseModel):
    code: str = Field(
        ...,
        description="A short, stable identifier for the error type (logic / validation / dependency)."
    )
    message: str = Field(
        ...,
        description="Human-readable message for the user or agent."
    )
    hint: str | None = Field(
        None,
        description="Guidance for fixing the issue (e.g., use a path relative to the allowed root)."
    )
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Technical or diagnostic details."
    )


class ToolResult(BaseModel):
    ok: bool = Field(
        ...,
        description="Indicates whether the operation succeeded."
    )
    data: dict[str, Any] = Field(
        default_factory=dict,
        description="Result or output of the operation."
    )
    error: ErrorInfo | None = Field(
        None,
        description="Present only if ok is false."
    )
