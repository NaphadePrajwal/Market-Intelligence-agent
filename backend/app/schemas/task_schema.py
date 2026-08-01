"""
schemas/task_schema.py
Pydantic response schemas for Task-related API endpoints.

Design rationale:
    These are OUTPUT-only shapes (API responses). They are intentionally
    separate from the internal Task model (models/task.py) for two reasons:
    1. API consumers should see stable, versioned response shapes even if
       the internal model evolves.
    2. The response shapes omit sensitive or verbose internal fields
       (e.g., raw input_data) unless explicitly exposed.

    Conversion from Task -> TaskResponse is done in the endpoint handler,
    not in the service layer, keeping a clean separation of concerns.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.models.enums import AgentType, Priority, TaskStatus


class TaskLogResponse(BaseModel):
    """Serialised representation of a single TaskLog entry."""

    timestamp: str = Field(description="ISO-8601 timestamp.")
    level: str = Field(description="'info' | 'warning' | 'error'")
    message: str = Field(description="Human-readable event description.")
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Machine-readable key-value pairs.",
    )


class ExecutionMetadataResponse(BaseModel):
    """Serialised representation of per-task execution statistics."""

    retry_count: int
    max_retries: int
    estimated_duration_s: Optional[float]
    estimated_token_usage: Optional[int]
    actual_duration_s: Optional[float]
    actual_token_usage: Optional[int]


class TaskResponse(BaseModel):
    """
    Full task detail response - used by GET /api/workflow/{id}/tasks/{task_id}.

    Contains all fields necessary for a detailed task inspector view.
    """

    id: str
    title: str
    description: str
    agent: AgentType
    status: TaskStatus
    priority: Priority
    depends_on: list[str]
    output_data: dict[str, Any]
    execution_metadata: ExecutionMetadataResponse
    error_info: Optional[str]
    logs: list[TaskLogResponse]
    tags: list[str]
    metadata: dict[str, Any]
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]

    @classmethod
    def from_task(cls, task: Any) -> "TaskResponse":
        """
        Convert an internal Task model to a TaskResponse.

        Args:
            task: Task instance (or dict that can be coerced to Task).
        """
        from app.models.task import Task as TaskModel
        if isinstance(task, dict):
            task = TaskModel(**task)

        return cls(
            id=task.id,
            title=task.title,
            description=task.description,
            agent=task.agent,
            status=task.status,
            priority=task.priority,
            depends_on=task.depends_on,
            output_data=task.output_data,
            execution_metadata=ExecutionMetadataResponse(
                retry_count=task.execution_metadata.retry_count,
                max_retries=task.execution_metadata.max_retries,
                estimated_duration_s=task.execution_metadata.estimated_duration_s,
                estimated_token_usage=task.execution_metadata.estimated_token_usage,
                actual_duration_s=task.execution_metadata.actual_duration_s,
                actual_token_usage=task.execution_metadata.actual_token_usage,
            ),
            error_info=task.error_info,
            logs=[
                TaskLogResponse(
                    timestamp=log.timestamp.isoformat(),
                    level=log.level,
                    message=log.message,
                    metadata=log.metadata,
                )
                for log in task.logs
            ],
            tags=task.tags,
            metadata=task.metadata,
            created_at=task.created_at.isoformat(),
            started_at=task.started_at.isoformat() if task.started_at else None,
            completed_at=task.completed_at.isoformat() if task.completed_at else None,
        )


class TaskSummary(BaseModel):
    """
    Lightweight task summary - used in workflow list views and dashboard cards.

    Contains only identity, status, and timing. Omits logs and full output.
    """

    id: str
    title: str
    agent: AgentType
    status: TaskStatus
    priority: Priority
    depends_on: list[str]
    actual_duration_s: Optional[float]
    actual_token_usage: Optional[int]
    error_info: Optional[str]
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]
