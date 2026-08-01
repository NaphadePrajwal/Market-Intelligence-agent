"""
models/task.py
Task model - the atomic unit of work in the workflow orchestration system.

Design rationale:

1. Immutability via model_copy():
   Task instances are never mutated in-place. Lifecycle methods (start,
   complete, fail, add_log) always return a NEW Task via model_copy(update=...).
   This is safe for concurrent reads and simplifies LangGraph state merging.

2. Nested ExecutionMetadata:
   Keeping execution statistics in a dedicated sub-model (a) groups related
   fields visually, (b) allows future serialisation/indexing of just the
   metadata, and (c) allows different agents to carry different metadata
   shapes without schema changes (extend ExecutionMetadata, not Task).

3. TaskLog as structured records:
   Each log entry is a typed object (not a raw string) so that future
   observability tools can filter/aggregate by level, timestamp, or metadata
   content without parsing raw strings.

4. Lifecycle methods on the model:
   start(), complete(), fail(), add_log() encapsulate the business rules for
   state transitions (e.g., start() only makes sense from PLANNED/READY/RETRYING).
   Callers don't need to know internal field names - they just call the method.

5. Serialisability:
   Task.model_dump() produces a plain JSON-serialisable dict.
   Task(**task_dict) reconstructs it cleanly.
   This supports storage in the WorkflowState.tasks dict and future
   persistence backends (Redis, Postgres) without schema changes.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AgentType, Priority, TaskStatus


# ?? Sub-models ????????????????????????????????????????????????????????????????

class TaskLog(BaseModel):
    """
    A single immutable log entry attached to a Task.

    Structured (not raw strings) so that observability tooling can:
    - Filter by level ("error" only, for alerting)
    - Aggregate by timestamp (time-series charting)
    - Attach machine-readable metadata (token counts, latencies, etc.)
    """

    model_config = ConfigDict(frozen=True)  # Log entries are immutable once written

    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="Wall-clock time when this event was recorded.",
    )
    level: Literal["info", "warning", "error"] = Field(
        default="info",
        description="Severity level. Mirrors standard logging levels.",
    )
    message: str = Field(
        description="Human-readable description of the event.",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary key-value pairs (token counts, URLs, durations).",
    )


class ExecutionMetadata(BaseModel):
    """
    Per-task execution statistics collected at runtime.

    Estimated fields are set by the planner at task creation time.
    Actual fields are populated by the executing node upon completion.
    Discrepancy between estimated and actual supports future cost tracking
    and dynamic scheduling optimisation.
    """

    retry_count: int = Field(
        default=0,
        ge=0,
        description="Number of times this task has been retried after failure.",
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        description="Maximum number of retries before the task is marked FAILED.",
    )
    estimated_duration_s: Optional[float] = Field(
        default=None,
        description="Planner's estimate of wall-clock duration in seconds.",
    )
    estimated_token_usage: Optional[int] = Field(
        default=None,
        description="Planner's estimate of total tokens (prompt + completion).",
    )
    actual_duration_s: Optional[float] = Field(
        default=None,
        description="Measured wall-clock duration from start to completion.",
    )
    actual_token_usage: Optional[int] = Field(
        default=None,
        description="Measured total tokens used. None if the LLM did not report it.",
    )


# ?? Core Task model ???????????????????????????????????????????????????????????

class Task(BaseModel):
    """
    The atomic unit of work in the workflow orchestration system.

    A Task represents a single agent execution within a Workflow.
    It tracks every aspect of that execution: identity, scheduling, inputs,
    outputs, lifecycle status, error details, and a full audit log.

    Instances are created by WorkflowService.create_task() and stored in
    WorkflowState.tasks. They are mutated ONLY via lifecycle methods which
    return new instances (immutable update pattern).

    Fields
    ------
    id             : Immutable UUID. Set once at creation.
    title          : Short human-readable name shown in dashboards.
    description    : Full intent/mandate of the task.
    agent          : Which AgentType will execute this task.
    status         : Current lifecycle status (TaskStatus enum).
    priority       : Scheduling priority (Priority enum).
    depends_on     : List of task IDs that must COMPLETE before this runs.
    input_data     : Arbitrary context passed to the agent at execution time.
    output_data    : Populated by the agent upon successful completion.
    execution_metadata : Estimated + actual performance statistics.
    error_info     : Exception message if the task failed.
    logs           : Ordered list of TaskLog entries (full audit trail).
    tags           : Free-form labels for filtering/grouping.
    metadata       : Extensible extra fields (model name, temperature, etc.).
    created_at     : Wall-clock time when the task was created.
    started_at     : Wall-clock time when execution began.
    completed_at   : Wall-clock time when execution ended (success or failure).
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # ?? Identity (immutable) ??????????????????????????????????????????????????
    id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Universally unique identifier. Immutable after creation.",
    )
    title: str = Field(
        description="Short human-readable task name for display in dashboards.",
    )
    description: str = Field(
        description="Full intent and mandate of the task.",
    )

    # ?? Classification ????????????????????????????????????????????????????????
    agent: AgentType = Field(
        description="The agent type responsible for executing this task.",
    )
    status: TaskStatus = Field(
        default=TaskStatus.PLANNED,
        description="Current lifecycle stage.",
    )
    priority: Priority = Field(
        default=Priority.MEDIUM,
        description="Scheduling priority relative to other tasks.",
    )

    # ?? Dependencies ??????????????????????????????????????????????????????????
    depends_on: list[str] = Field(
        default_factory=list,
        description=(
            "Task IDs that must reach COMPLETED status before this task "
            "can transition to READY. Enables future DAG-based scheduling."
        ),
    )

    # ?? Data ??????????????????????????????????????????????????????????????????
    input_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary context provided to the agent at execution time.",
    )
    output_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Structured results produced by the agent. Populated on COMPLETED.",
    )

    # ?? Performance ???????????????????????????????????????????????????????????
    execution_metadata: ExecutionMetadata = Field(
        default_factory=ExecutionMetadata,
        description="Estimated and actual execution statistics.",
    )

    # ?? Error info ????????????????????????????????????????????????????????????
    error_info: Optional[str] = Field(
        default=None,
        description="Exception or error message if the task reached FAILED status.",
    )

    # ?? Audit trail ???????????????????????????????????????????????????????????
    logs: list[TaskLog] = Field(
        default_factory=list,
        description="Ordered, append-only log of every event during this task's life.",
    )

    # ?? Labels & extensions ???????????????????????????????????????????????????
    tags: list[str] = Field(
        default_factory=list,
        description="Free-form labels. Used for filtering and grouping in dashboards.",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Extensible extra fields. Examples: preferred_model, temperature, "
            "rag_index_id, approval_required. Never hardcoded - use metadata."
        ),
    )

    # ?? Timestamps ????????????????????????????????????????????????????????????
    created_at: datetime = Field(
        default_factory=datetime.now,
        description="Wall-clock time when this task was created.",
    )
    started_at: Optional[datetime] = Field(
        default=None,
        description="Wall-clock time when execution began (status -> RUNNING).",
    )
    completed_at: Optional[datetime] = Field(
        default=None,
        description="Wall-clock time when execution ended (COMPLETED or FAILED).",
    )

    # ?? Lifecycle methods (immutable update pattern) ??????????????????????????

    def start(self) -> "Task":
        """
        Transition this task to RUNNING status.

        Returns a new Task with status=RUNNING, started_at=now,
        and a new 'info' log entry. Does not mutate the current instance.
        """
        now = datetime.now()
        entry = TaskLog(
            timestamp=now,
            level="info",
            message=f"Task '{self.title}' execution started.",
        )
        return self.model_copy(update={
            "status":     TaskStatus.RUNNING,
            "started_at": now,
            "logs":       self.logs + [entry],
        })

    def complete(
        self,
        output_data: dict[str, Any],
        actual_duration_s: float,
        actual_token_usage: Optional[int] = None,
    ) -> "Task":
        """
        Transition this task to COMPLETED status.

        Args:
            output_data:        Structured results from the agent.
            actual_duration_s:  Measured wall-clock duration in seconds.
            actual_token_usage: Total tokens used (prompt + completion), if known.

        Returns a new Task with status=COMPLETED, output populated,
        execution_metadata updated, and a completion log entry.
        """
        now = datetime.now()
        tokens_msg = (
            f", tokens: {actual_token_usage:,}"
            if actual_token_usage is not None
            else ""
        )
        entry = TaskLog(
            timestamp=now,
            level="info",
            message=(
                f"Task '{self.title}' completed successfully "
                f"in {actual_duration_s:.1f}s{tokens_msg}."
            ),
            metadata={
                "duration_s":    actual_duration_s,
                "token_usage":   actual_token_usage,
                "output_keys":   list(output_data.keys()),
            },
        )
        updated_meta = self.execution_metadata.model_copy(update={
            "actual_duration_s":    actual_duration_s,
            "actual_token_usage":   actual_token_usage,
        })
        return self.model_copy(update={
            "status":              TaskStatus.COMPLETED,
            "completed_at":        now,
            "output_data":         output_data,
            "execution_metadata":  updated_meta,
            "logs":                self.logs + [entry],
        })

    def fail(self, error_message: str) -> "Task":
        """
        Transition this task to FAILED status.

        Args:
            error_message: The exception or error description.

        Returns a new Task with status=FAILED, error_info populated,
        and an 'error' log entry.
        """
        now = datetime.now()
        entry = TaskLog(
            timestamp=now,
            level="error",
            message=f"Task '{self.title}' failed: {error_message[:300]}",
            metadata={"error": error_message},
        )
        return self.model_copy(update={
            "status":       TaskStatus.FAILED,
            "completed_at": now,
            "error_info":   error_message,
            "logs":         self.logs + [entry],
        })

    def skip(self, reason: str) -> "Task":
        """
        Transition this task to SKIPPED status.

        Used when a dependency has failed and this task cannot run.
        """
        entry = TaskLog(
            level="warning",
            message=f"Task '{self.title}' skipped: {reason}",
        )
        return self.model_copy(update={
            "status": TaskStatus.SKIPPED,
            "logs":   self.logs + [entry],
        })

    def add_log(
        self,
        message: str,
        level: Literal["info", "warning", "error"] = "info",
        metadata: Optional[dict[str, Any]] = None,
    ) -> "Task":
        """
        Append a structured log entry to this task's audit trail.

        Returns a new Task with the entry appended. Does not change status.
        """
        entry = TaskLog(level=level, message=message, metadata=metadata or {})
        return self.model_copy(update={"logs": self.logs + [entry]})

    def to_summary(self) -> dict[str, Any]:
        """
        Lightweight dict representation for list views and dashboards.
        Contains identity, status, and key timing fields only.
        """
        return {
            "id":               self.id,
            "title":            self.title,
            "agent":            self.agent.value,
            "status":           self.status.value,
            "priority":         self.priority.value,
            "depends_on":       self.depends_on,
            "actual_duration_s": self.execution_metadata.actual_duration_s,
            "actual_token_usage": self.execution_metadata.actual_token_usage,
            "error_info":       self.error_info,
            "created_at":       self.created_at.isoformat(),
            "started_at":       self.started_at.isoformat() if self.started_at else None,
            "completed_at":     self.completed_at.isoformat() if self.completed_at else None,
        }
