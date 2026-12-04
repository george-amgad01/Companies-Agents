"""Agent-specific schemas."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class AgentRegistration(BaseModel):
    agent_id: str
    name: str
    description: str
    capabilities: list[str] = Field(default_factory=list)
    status: str = Field(default="registered")
    implementation_status: str = Field(default="pending_configuration")
    registration_status: str = Field(default="registered")
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    permission_requirements: list[str] = Field(default_factory=list)
    execution_interface: str = Field(default="orchestrator_dispatch")


class AgentSlot(BaseModel):
    slot_number: int
    agent_id: str
    name: str
    description: str
    capabilities: list[str] = Field(default_factory=list)
    status: str
    implementation_status: str
    registration_status: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    permission_requirements: list[str] = Field(default_factory=list)
    execution_interface: str = Field(default="orchestrator_dispatch")
