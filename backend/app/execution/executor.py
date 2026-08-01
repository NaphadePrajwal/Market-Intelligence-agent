"""
execution/executor.py
TaskExecutor - executes one task, handles all errors, returns structured output.

Design rationale:

1. Never raises (guaranteed):
   TaskExecutor.execute() wraps ALL code paths in try/except.
   Exceptions from agent modules, context builders, or validation are ALL
   caught and converted to structured TaskExecutionResult objects.
   The ExecutionEngine never needs to handle unexpected exceptions from the executor.

2. Three failure categories:
   - agent_error:      Agent completed but returned failed_node in its output dict.
                       Indicates a detected failure (rate limit, empty output, etc.).
   - validation_error: Agent output is missing required keys or malformed.
                       Future use: add output schema validation per adapter.
   - unexpected:       Python exception from agent code, context builder, etc.
                       True unrecoverable error - logged with full traceback.

3. Output isolation via output_keys:
   extract_state_updates() filters agent output through adapter.output_keys.
   Agents can only write to the WorkflowState fields they are permitted to write.
   All other fields in agent output are silently discarded.
   This prevents one agent from accidentally overwriting another agent's output.

4. execution_logs separated from state_updates:
   Agents return execution_logs (list[str]) which always gets propagated to
   WorkflowState.execution_logs (append reducer). This is handled separately
   from state_updates (pipeline fields) to keep concerns clean.

5. TaskExecutionResult as the complete contract:
   The result carries everything the engine needs:
   - output_data: stored in Task.output_data (for observability)
   - state_updates: merged into WorkflowState pipeline fields
   - error: stored in Task.error_info
   - duration_s: stored in Task.execution_metadata.actual_duration_s
   - execution_logs: appended to WorkflowState.execution_logs
   - is_fatal_failure: determines whether the engine aborts the workflow
"""

from __future__ import annotations

import logging
import traceback
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.models.enums import AgentType
from app.models.task import Task
from app.models.workflow import WorkflowState
from app.execution.agent_registry import AgentAdapter
from app.execution.execution_metrics import MetricsCollector, TaskTimer

logger = logging.getLogger(__name__)


# ?? Structured error model ????????????????????????????????????????????????????

class ExecutionError(BaseModel):
    """
    Structured error record for a failed task execution.

    Stored in TaskExecutionResult.error and eventually in Task.error_info.
    Using a Pydantic model (not a raw string) enables:
    - Structured logging to APM tools (Datadog, Sentry, etc.)
    - Filtering by error_type in dashboards
    - Future alerting rules (e.g., alert on is_fatal=True)

    Fields:
        task_id:    Which task failed.
        agent_type: Which agent was running when the failure occurred.
        error_type: Category - 'agent_error' | 'validation_error' | 'unexpected'.
        message:    Human-readable description (truncated to 500 chars in storage).
        tb_summary: First 3 lines of traceback for unexpected errors.
        is_fatal:   Whether this error aborts the workflow.
        timestamp:  ISO-8601 wall-clock time of the failure.
    """
    task_id:    str
    agent_type: AgentType
    error_type: str                      # 'agent_error' | 'validation_error' | 'unexpected'
    message:    str
    tb_summary: Optional[str]   = None  # traceback summary for unexpected errors
    is_fatal:   bool            = True
    timestamp:  str             = Field(default_factory=lambda: datetime.now().isoformat())

    def to_log_string(self) -> str:
        """Format for structured log output."""
        parts = [
            f"task={self.task_id}",
            f"agent={self.agent_type.value}",
            f"type={self.error_type}",
            f"fatal={self.is_fatal}",
            f"msg={self.message[:200]}",
        ]
        return " ".join(parts)


# ?? Task execution result ?????????????????????????????????????????????????????

class TaskExecutionResult(BaseModel):
    """
    Complete structured output from executing one task.

    This is the contract between TaskExecutor and ExecutionEngine.
    The engine reads this result and:
    1. Calls WorkflowService.complete_task(output_data, duration_s) or fail_task().
    2. Merges state_updates into the returned WorkflowState partial dict.
    3. Appends execution_logs to WorkflowState.execution_logs.
    4. Sets failed_node if is_fatal_failure=True.

    Fields:
        task_id:          Task that was executed.
        agent_type:       Agent that ran it.
        success:          True if agent returned without error.
        output_data:      Summary stored in Task.output_data (for observability).
        state_updates:    Pipeline fields to merge into WorkflowState.
        error:            Structured error (None if success=True).
        duration_s:       Wall-clock execution time.
        token_usage:      LLM token consumption (if available in agent output).
        execution_logs:   Log lines from the agent (appended to WorkflowState).
        is_fatal_failure: True -> engine sets failed_node and aborts workflow.
    """
    task_id:          str
    agent_type:       AgentType
    success:          bool

    output_data:      dict[str, Any]          = Field(default_factory=dict)
    state_updates:    dict[str, Any]          = Field(default_factory=dict)

    error:            Optional[ExecutionError] = None
    duration_s:       float                   = 0.0
    token_usage:      Optional[int]           = None
    execution_logs:   list[str]               = Field(default_factory=list)
    is_fatal_failure: bool                    = False


# ?? Task Executor ?????????????????????????????????????????????????????????????

class TaskExecutor:
    """
    Executes one Task via its registered AgentAdapter.

    Single Responsibility:
    - Delegate context building to AgentAdapter.build_context().
    - Call adapter.run_fn() with the built context.
    - Parse agent output: detect errors, extract state updates, build result.
    - Catch and convert ALL exceptions - never propagate to ExecutionEngine.

    This class does NOT:
    - Update WorkflowState (the engine does that).
    - Know about LangGraph or graph routing.
    - Implement retry logic (the engine does that).
    - Manage task lifecycle (WorkflowService does that).

    Dependency Injection:
        metrics_collector is injected so tests can mock timing.
        Default: MetricsCollector() (stateless, zero setup cost).
    """

    def __init__(
        self,
        metrics_collector: Optional[MetricsCollector] = None,
    ) -> None:
        self._metrics = metrics_collector or MetricsCollector()

    def execute(
        self,
        task:    Task,
        adapter: AgentAdapter,
        state:   WorkflowState,
    ) -> TaskExecutionResult:
        """
        Execute one task. Always returns a TaskExecutionResult. Never raises.

        Call flow:
            1. Start TaskTimer.
            2. Build agent context via adapter.build_context().
            3. Call adapter.run_fn() with the context dict.
            4. Parse result: success path or failure path.
               (Agent signalling failure via failed_node is handled in parse.)
            5. On any Python exception: build failure result.

        Args:
            task:    The Task to execute (should be in PLANNED/READY status).
            adapter: The AgentAdapter wrapping the agent module.
            state:   Current WorkflowState (read-only from executor's view).

        Returns:
            A complete TaskExecutionResult regardless of outcome.
        """
        timer: TaskTimer = self._metrics.start_timer(task.id, task.agent)

        logger.info(
            "[executor] START task=%s agent=%s priority=%s",
            task.id, task.agent.value, task.priority.value,
        )

        try:
            # ?? Build agent context ????????????????????????????????????????????
            ctx = adapter.build_context(task, state)

            # ?? Execute agent ??????????????????????????????????????????????????
            agent_output: dict[str, Any] = adapter.run_fn(ctx)

            # ?? Parse output ???????????????????????????????????????????????????
            return self._parse_agent_output(task, adapter, agent_output, timer)

        except Exception as exc:
            tb = traceback.format_exc()
            logger.exception(
                "[executor] Unexpected exception task=%s agent=%s",
                task.id, task.agent.value,
            )
            return self._build_failure_result(
                task=task,
                adapter=adapter,
                error_type="unexpected",
                message=str(exc),
                timer=timer,
                tb_summary="\n".join(tb.splitlines()[:6]),  # first 6 lines
            )

    # ?? Private parsing ???????????????????????????????????????????????????????

    def _parse_agent_output(
        self,
        task:         Task,
        adapter:      AgentAdapter,
        agent_output: dict[str, Any],
        timer:        TaskTimer,
    ) -> TaskExecutionResult:
        """
        Parse a successfully-called agent output.

        Agents signal failure by including 'failed_node' in their output dict.
        This is the existing contract used throughout the codebase - preserved here.
        """
        # Agents signal failure via failed_node in their output dict
        if agent_output.get("failed_node"):
            agent_errors = agent_output.get("errors") or [
                f"Agent {task.agent.value} returned failed_node without error detail"
            ]
            primary_error = agent_errors[0] if agent_errors else "Unknown agent failure"
            extra_errors  = agent_errors[1:] if len(agent_errors) > 1 else []
            return self._build_failure_result(
                task=task,
                adapter=adapter,
                error_type="agent_error",
                message=primary_error,
                timer=timer,
                failed_node=agent_output.get("failed_node"),
                extra_errors=extra_errors,
            )

        # ?? Success path ???????????????????????????????????????????????????????
        duration_s = timer.elapsed_s()

        # Extract only the permitted WorkflowState fields
        state_updates = adapter.extract_state_updates(agent_output)

        # Build a lightweight output summary for Task.output_data
        output_data = _build_output_summary(agent_output, adapter.output_keys)

        logger.info(
            "[executor] DONE task=%s duration=%.1fs keys=%s",
            task.id, duration_s, list(state_updates.keys()),
        )

        return TaskExecutionResult(
            task_id=task.id,
            agent_type=task.agent,
            success=True,
            output_data=output_data,
            state_updates=state_updates,
            duration_s=duration_s,
            token_usage=agent_output.get("token_usage"),
            execution_logs=agent_output.get("execution_logs", []),
        )

    def _build_failure_result(
        self,
        task:         Task,
        adapter:      AgentAdapter,
        error_type:   str,
        message:      str,
        timer:        TaskTimer,
        failed_node:  Optional[str]   = None,
        tb_summary:   Optional[str]   = None,
        extra_errors: Optional[list[str]] = None,
    ) -> TaskExecutionResult:
        """Build a structured failure TaskExecutionResult."""
        duration_s = timer.elapsed_s()
        is_fatal   = adapter.is_fatal_on_failure

        error = ExecutionError(
            task_id=task.id,
            agent_type=task.agent,
            error_type=error_type,
            message=message[:500],
            tb_summary=tb_summary,
            is_fatal=is_fatal,
        )

        logger.warning("[executor] FAIL %s", error.to_log_string())

        # Pass through any extra state updates the agent provided before failing
        state_updates: dict[str, Any] = {}
        if failed_node:
            state_updates["failed_node"] = failed_node
        if extra_errors:
            state_updates["errors"] = extra_errors

        return TaskExecutionResult(
            task_id=task.id,
            agent_type=task.agent,
            success=False,
            output_data={},
            state_updates=state_updates,
            error=error,
            duration_s=duration_s,
            is_fatal_failure=is_fatal,
        )


# ?? Module-level singleton ????????????????????????????????????????????????????

_default_executor: TaskExecutor = TaskExecutor()


def get_executor() -> TaskExecutor:
    """Return the module-level TaskExecutor singleton."""
    return _default_executor


# ?? Private utility ???????????????????????????????????????????????????????????

def _build_output_summary(
    agent_output: dict[str, Any],
    output_keys:  list[str],
) -> dict[str, Any]:
    """
    Build a lightweight output summary for storage in Task.output_data.

    For string fields (e.g., research_results), stores word_count rather
    than the full content (which is in WorkflowState). For bool/int/float
    fields, stores the value directly. Keeps Task.output_data lean.

    Args:
        agent_output: Full agent output dict.
        output_keys:  List of keys the adapter is permitted to extract.

    Returns:
        Compact summary dict suitable for Task.output_data.
    """
    summary: dict[str, Any] = {}
    for key in output_keys:
        val = agent_output.get(key)
        if val is None:
            continue
        if isinstance(val, str) and len(val) > 100:
            # Store metrics, not content
            summary[f"{key}_char_count"] = len(val)
            summary[f"{key}_word_count"] = len(val.split())
        elif isinstance(val, (bool, int, float)):
            summary[key] = val
        elif isinstance(val, dict):
            summary[f"{key}_keys"] = list(val.keys())
        else:
            summary[key] = str(val)[:100]
    return summary
