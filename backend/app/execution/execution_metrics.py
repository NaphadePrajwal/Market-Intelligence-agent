"""
execution/execution_metrics.py
Metrics collection and aggregation for the Dynamic Execution Engine.

Design rationale:

1. Separation from workflow_service.get_statistics():
   workflow_service reads Task.execution_metadata for API-facing statistics.
   This module handles ENGINE-INTERNAL timing via TaskTimer - a lightweight
   start/elapsed utility that feeds actual_duration_s into each Task.

2. Dataclass for TaskTimer (not Pydantic):
   TaskTimer is a short-lived runtime object. It doesn't need serialisation,
   validation, or schema generation. A plain dataclass with __post_init__ is
   the right tool - zero overhead, no Pydantic cost at creation time.

3. Pydantic for TaskMetrics and WorkflowMetrics:
   These ARE serialised - stored inside WorkflowState.metadata, returned by
   API endpoints, potentially shipped to APM tools. Pydantic ensures consistent
   JSON structure and field validation.

4. Stateless MetricsCollector:
   No instance state - all methods are static. This means the collector can
   be injected, replaced with a mock in tests, or called from anywhere without
   side effects. Think of it as a namespace for related utility functions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.models.enums import AgentType


# ?? Runtime timer ?????????????????????????????????????????????????????????????

@dataclass
class TaskTimer:
    """
    Lightweight wall-clock timer for a single task execution.

    Created by MetricsCollector.start_timer() when the engine dispatches a task.
    Passed to MetricsCollector.record() when execution completes.

    Attributes:
        task_id:    ID of the task being timed.
        agent_type: Agent executing the task (for grouping in WorkflowMetrics).
        start_time: Wall-clock time when the timer was created.
    """
    task_id:    str
    agent_type: AgentType
    start_time: datetime = field(default_factory=datetime.now)

    def elapsed_s(self) -> float:
        """Return seconds elapsed since this timer was created."""
        return (datetime.now() - self.start_time).total_seconds()


# ?? Per-task metrics record ???????????????????????????????????????????????????

class TaskMetrics(BaseModel):
    """
    Immutable metrics record for one completed task execution.

    Stored in WorkflowMetrics.per_task. Serialisable to JSON for APM/observability
    tools (Datadog, Grafana, OpenTelemetry, etc.) without schema changes.

    Fields:
        task_id:      Task identifier.
        agent_type:   Agent that executed the task.
        start_time:   ISO-8601 execution start timestamp.
        end_time:     ISO-8601 execution end timestamp.
        duration_s:   Measured wall-clock duration in seconds.
        success:      True if the task reached COMPLETED status.
        token_usage:  LLM token consumption (if available from agent output).
        error:        Error message if success=False.
        retry_count:  Number of retries before final outcome.
    """
    task_id:     str
    agent_type:  AgentType
    start_time:  str                    # ISO-8601 string for JSON-friendliness
    end_time:    Optional[str]  = None
    duration_s:  Optional[float] = None
    success:     bool           = False
    token_usage: Optional[int]  = None
    error:       Optional[str]  = None
    retry_count: int            = 0


# ?? Workflow-level aggregate ??????????????????????????????????????????????????

class WorkflowMetrics(BaseModel):
    """
    Aggregate metrics for one complete workflow execution.

    Built by MetricsCollector.compute_workflow_metrics() after the graph
    finishes. Stored in WorkflowState.metadata["engine_metrics"] so it is
    accessible from the existing GET /api/workflow/{id}/stats endpoint
    without adding new API routes.

    Fields:
        workflow_id:       UUID of the workflow.
        total_duration_s:  Sum of all task durations (sequential pipeline ~= wall time).
        total_token_usage: Aggregated token count across all tasks.
        tasks_executed:    Total number of task executions attempted.
        tasks_succeeded:   Tasks that reached COMPLETED.
        tasks_failed:      Tasks that reached FAILED.
        per_task:          Full TaskMetrics record keyed by task_id.
        bottleneck_task:   task_id of the longest-running completed task.
        average_duration_s: Mean task duration (useful for future timeout tuning).
    """
    workflow_id:       str
    total_duration_s:  float                        = 0.0
    total_token_usage: int                          = 0
    tasks_executed:    int                          = 0
    tasks_succeeded:   int                          = 0
    tasks_failed:      int                          = 0
    per_task:          dict[str, TaskMetrics]       = Field(default_factory=dict)
    bottleneck_task:   Optional[str]                = None
    average_duration_s: Optional[float]             = None

    def absorb(self, metrics: TaskMetrics) -> None:
        """
        Add a TaskMetrics record to this aggregate.

        Called immediately after each task completes so that WorkflowMetrics
        stays up to date mid-execution (useful for future streaming dashboards).

        Args:
            metrics: The TaskMetrics produced by MetricsCollector.record().
        """
        self.per_task[metrics.task_id] = metrics
        self.tasks_executed += 1

        if metrics.success:
            self.tasks_succeeded += 1
        else:
            self.tasks_failed += 1

        dur = metrics.duration_s or 0.0
        self.total_duration_s += dur

        if metrics.token_usage:
            self.total_token_usage += metrics.token_usage

        # Update bottleneck
        current_bottleneck_dur = 0.0
        if self.bottleneck_task and self.bottleneck_task in self.per_task:
            current_bottleneck_dur = self.per_task[self.bottleneck_task].duration_s or 0.0
        if dur > current_bottleneck_dur and metrics.success:
            self.bottleneck_task = metrics.task_id

        # Recompute average
        completed_durs = [
            m.duration_s for m in self.per_task.values()
            if m.duration_s is not None and m.success
        ]
        if completed_durs:
            self.average_duration_s = sum(completed_durs) / len(completed_durs)

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serialisable dict for storage in WorkflowState.metadata."""
        return self.model_dump()


# ?? Stateless metrics collector ???????????????????????????????????????????????

class MetricsCollector:
    """
    Stateless utility for creating and recording task execution metrics.

    All methods are static - no instance state. Inject this class (or a mock)
    into TaskExecutor and ExecutionEngine via constructor injection.

    Usage:
        collector = MetricsCollector()
        timer = collector.start_timer("research_task", AgentType.RESEARCH)
        # ... run the agent ...
        task_metrics = collector.record(timer, success=True, token_usage=4200)
    """

    @staticmethod
    def start_timer(task_id: str, agent_type: AgentType) -> TaskTimer:
        """
        Create and start a TaskTimer for the given task.

        Args:
            task_id:    ID of the task about to execute.
            agent_type: Agent that will execute the task.

        Returns:
            A running TaskTimer (start_time = now).
        """
        return TaskTimer(task_id=task_id, agent_type=agent_type)

    @staticmethod
    def record(
        timer: TaskTimer,
        success: bool,
        token_usage: Optional[int] = None,
        error: Optional[str] = None,
        retry_count: int = 0,
    ) -> TaskMetrics:
        """
        Stop the timer and produce an immutable TaskMetrics record.

        Args:
            timer:        The TaskTimer created by start_timer().
            success:      Whether the task succeeded.
            token_usage:  Tokens consumed (from agent output, if available).
            error:        Error message on failure.
            retry_count:  Number of retries before this outcome.

        Returns:
            A complete, immutable TaskMetrics record.
        """
        now = datetime.now()
        return TaskMetrics(
            task_id=timer.task_id,
            agent_type=timer.agent_type,
            start_time=timer.start_time.isoformat(),
            end_time=now.isoformat(),
            duration_s=timer.elapsed_s(),
            success=success,
            token_usage=token_usage,
            error=error,
            retry_count=retry_count,
        )

    @staticmethod
    def compute_workflow_metrics(
        workflow_id: str,
        task_metrics_list: list[TaskMetrics],
    ) -> WorkflowMetrics:
        """
        Compute aggregate WorkflowMetrics from a list of TaskMetrics records.

        Used at the end of the workflow to produce a final summary.
        Also useful for testing (build from any list of metrics objects).

        Args:
            workflow_id:        The workflow's UUID.
            task_metrics_list:  All TaskMetrics records from the run.

        Returns:
            Fully populated WorkflowMetrics aggregate.
        """
        wm = WorkflowMetrics(workflow_id=workflow_id)
        for tm in task_metrics_list:
            wm.absorb(tm)
        return wm
