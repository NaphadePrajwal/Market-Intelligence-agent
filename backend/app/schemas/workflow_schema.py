"""
schemas/workflow_schema.py
Pydantic response schemas for Workflow-related API endpoints.

These shapes define the API contract for the new workflow observability
endpoints. They are stable, versioned output shapes separate from
the internal WorkflowState model.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.models.enums import WorkflowStatus
from app.schemas.task_schema import TaskSummary


class WorkflowSummary(BaseModel):
    """
    Lightweight workflow overview - used by GET /api/workflow/{workflow_id}.

    Contains overall status, task counts, and task summaries.
    Does not include the full report text or detailed logs.
    """

    workflow_id: str
    user_query: str
    workflow_status: WorkflowStatus
    total_tasks: int
    completed: int
    failed: int
    running: int
    pending: int
    tasks: list[dict[str, Any]] = Field(
        description="List of TaskSummary dicts for all tasks in the workflow.",
    )
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]
    total_duration_s: Optional[float]
    errors: list[str] = Field(default_factory=list)


class ExecutionStats(BaseModel):
    """
    Detailed execution statistics - used by GET /api/workflow/{workflow_id}/metrics.

    Provides per-agent breakdowns, timing, token usage, and quality metrics.
    Designed for future observability dashboards and cost-tracking integrations.
    """

    workflow_id: str = Field(description="Workflow this stat block belongs to.")
    
    # Task 8 specific metrics
    planning_time_s: float = Field(description="Time spent in the Planner agent in seconds.")
    execution_time_s: float = Field(description="Total pipeline wall-clock time in seconds.")
    token_usage: int = Field(description="Sum of all agent token usage (if reported).")
    model_used: str = Field(description="The LLM model used for this workflow.")
    agent_count: int = Field(description="Number of distinct agents used in the workflow.")
    task_count: int = Field(description="Total number of tasks planned/executed.")
    parallelizable_task_count: int = Field(description="Number of tasks that could be run in parallel.")
    completed_tasks: int = Field(description="Total completed tasks.")
    failed_tasks: int = Field(description="Total failed tasks.")

    # Original fields
    total_duration_s: float = Field(description="Total pipeline wall-clock time in seconds.")
    total_token_usage: int = Field(description="Sum of all agent token usage (if reported).")
    tasks_by_status: dict[str, int] = Field(description="Count of tasks in each TaskStatus.")
    tasks_by_agent: dict[str, dict[str, Any]] = Field(description="Per-agent breakdown.")
    longest_task: Optional[str] = Field(default=None)
    fastest_task: Optional[str] = Field(default=None)
    chart_generated: bool = Field(description="Whether the chart PNG was created.")
    editor_approved: bool = Field(description="Whether the editor approved on first pass.")
    word_count: int = Field(description="Final report word count.")
    failed_node: Optional[str] = Field(default=None)
    error_count: int = Field(description="Total number of error entries (fatal + non-fatal).")


class WorkflowLogsResponse(BaseModel):
    """Response for GET /api/workflow/{workflow_id}/logs."""

    workflow_id: str
    execution_logs: list[str] = Field(description="Timestamped log lines from all nodes.")
    execution_history: list[str] = Field(description="High-level event history (START/COMPLETE/FAIL).")
    total_log_entries: int
