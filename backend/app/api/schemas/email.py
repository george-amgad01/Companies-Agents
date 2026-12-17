"""Request schemas for the Email Agent API."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class EmailImportRequest(BaseModel):
    emails: list[dict[str, Any]] = Field(default_factory=list)
    email: Optional[dict[str, Any]] = None
    process: bool = False


class EmailProcessRequest(BaseModel):
    force: bool = False


class BatchProcessRequest(BaseModel):
    email_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=50, ge=1, le=200)


class AnalyzeRequest(BaseModel):
    email: dict[str, Any]


class SamplesRequest(BaseModel):
    process: bool = True
