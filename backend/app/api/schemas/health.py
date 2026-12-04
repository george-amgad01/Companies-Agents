"""Health schemas."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class IntegrationStatus(BaseModel):
    name: str
    status: str
    configured: bool = False
    details: dict[str, Any] = Field(default_factory=dict)
