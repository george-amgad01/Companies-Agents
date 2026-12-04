"""Base Pydantic schemas shared across the API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class BaseResponse(BaseModel):
    success: bool = Field(default=True)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorDetail(BaseModel):
    error: str
    code: str
    message: str
    details: Optional[dict[str, Any]] = None


class HealthResponse(BaseResponse):
    status: str = Field(description="Overall platform health status")
    orchestrator: str = Field(description="Orchestrator status")
    agents_registered: int = Field(description="Number of registered agents")
    agents_ready: int = Field(description="Number of ready agents")
    kilo_gateway: str = Field(description="Kilo Gateway integration status")
    database: str = Field(description="Database connectivity status")
    redis: str = Field(description="Redis connectivity status")
    version: str = Field(default="1.0.0-foundation")


class AgentSummary(BaseModel):
    agent_id: str
    name: str
    description: str
    status: str
    implementation_status: str
    registration_status: str
    capabilities: list[str] = Field(default_factory=list)
    permission_requirements: list[str] = Field(default_factory=list)


class AgentDetail(AgentSummary):
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    execution_interface: str = Field(default="orchestrator_dispatch")


class TaskSubmitRequest(BaseModel):
    agent_id: str = Field(description="Target agent ID")
    input: dict[str, Any] = Field(default_factory=dict, description="Task input payload")
    metadata: Optional[dict[str, Any]] = Field(default=None)


class TaskResponse(BaseResponse):
    task_id: str = Field(description="Unique task identifier")
    agent_id: str
    status: str
    output: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class TaskHistoryItem(BaseModel):
    task_id: str
    agent_id: str
    status: str
    created_at: datetime
    updated_at: datetime
