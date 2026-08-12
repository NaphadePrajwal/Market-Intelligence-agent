"""
execution/execution_engine.py
ExecutionEngine - the central orchestrator of the Dynamic Execution Engine.

Design rationale:

1. Zero business logic:
   The engine has NO knowledge of research, writing, editing, or analysis.
   It does not know what research_results, report_draft, or chart_status mean.
   It only asks: "What task runs next? Dispatch it. What happened? Update state."
   All business knowledge lives in AgentAdapter definitions in workflow_runner.py.

2. Full Dependency Injection:
   Scheduler, AgentRegistry, TaskExecutor, and MetricsCollector are ALL injected
   in __init__. The engine is 100% testable with mocks for any collaborator.
   No global state is accessed from inside the engine.

3. Single entry point for LangGraph:
   run_next_task(state) -> dict is the ONLY method called by the LangGraph node.
   It returns a partial WorkflowState update dict that LangGraph merges.
   is_complete(state) -> bool is the ONLY method called by the router function.

4. Fatal vs non-fatal failure handling:
   - Fatal (adapter.is_fatal_on_failure=True):
       Sets failed_node + workflow_status=FAILED.
       Skips all downstream blocked tasks.
       Router sees failed_node and routes to END.
   - Non-fatal (adapter.is_fatal_on_failure=False):
       Records error in WorkflowState.errors.
       Updates task to FAILED.
       Does NOT set failed_node.
       Router sees no failed_node and loops back for the next task.

5. Stuck workflow detection:
   If get_next_ready_task() returns None but the workflow is not complete
   (is_workflow_complete() returns False), the workflow is stuck in a deadlock.
   This means a task is PLANNED but its dependencies will never complete.
   The engine signals this by setting workflow_status=FAILED with a clear message.

6. Metrics collection:
   The engine coordinates the MetricsCollector - starts a timer before
   calling the executor, records metrics after. This keeps timing logic out
   of both the executor and the agents.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from typing import Any, Optional

from app.models.enums import WorkflowStatus
from app.models.task import Task
from app.models.workflow import WorkflowState
from app.services import workflow_service
from app.execution.scheduler import Scheduler, get_scheduler
from app.execution.agent_registry import AgentRegistry, AgentNotFoundError, get_registry
from app.execution.executor import TaskExecutor, TaskExecutionResult, get_executor
from app.execution.execution_metrics import MetricsCollector, TaskMetrics, WorkflowMetrics

logger = logging.getLogger(__name__)


class ExecutionEngine:
    """
    The central orchestrator of the Dynamic Execution Engine.

    Coordinates: Scheduler -> AgentRegistry -> TaskExecutor -> WorkflowService.

    Called by LangGraph once per graph step (once per task execution):
        execute_task_node(state) -> engine.run_next_task(state) -> dict update

    The engine is designed so that EACH LangGraph step executes exactly ONE task.
    This means LangGraph checkpointing captures state after every task - enabling
    fine-grained recovery, streaming, and observability.

    Responsibilities:
    1. Identify the next task via Scheduler.
    2. Resolve its agent via AgentRegistry.
    3. Delegate execution to TaskExecutor.
    4. Update Task lifecycle via WorkflowService (start/complete/fail).
    5. Return a merged partial state dict for LangGraph.
    6. Record metrics via MetricsCollector.
    7. Handle stuck/complete workflow transitions.
    8. Skip blocked tasks on fatal failure.

    Does NOT:
    - Execute agents directly.
    - Know about specific pipeline fields (research_results, report_draft, etc.).
    - Manage LangGraph edges or routing.
    - Implement retry policies (future: check retry_count < max_retries).
    """

    def __init__(
        self,
        scheduler:         Scheduler,
        registry:          AgentRegistry,
        executor:          TaskExecutor,
        metrics_collector: Optional[MetricsCollector] = None,
    ) -> None:
        self.scheduler = scheduler
        self.registry  = registry
        self.executor  = executor
        self.metrics   = metrics_collector or MetricsCollector()

    async def run_ready_tasks(self, state: WorkflowState) -> dict[str, Any]:
        """
        Execute ALL ready tasks concurrently and return a merged partial WorkflowState update.

        This is the primary entry point, called once per LangGraph graph step.
        LangGraph merges the returned dict into the existing WorkflowState.
        """
        tasks_to_run = self.scheduler.get_all_ready_tasks(state)

        if not tasks_to_run:
            return self._handle_no_ready_task(state)

        logger.info(
            "[engine] Dispatching parallel batch of %d tasks for workflow=%s",
            len(tasks_to_run), state.workflow_id
        )

        max_concurrency = int(os.getenv("MAX_PARALLEL_TASKS", "5"))
        sem = asyncio.Semaphore(max_concurrency)

        async def _run_one(task: Task):
            task_id = task.id
            logger.info(
                "[engine] Dispatching task=%s agent=%s priority=%s",
                task_id, task.agent.value, task.priority.value
            )

            try:
                adapter = self.registry.resolve(task.agent)
            except AgentNotFoundError as exc:
                error_msg = str(exc)
                logger.error("[engine] %s", error_msg)
                fail_update = workflow_service.fail_task(state, task_id, error_msg)
                return {
                    **fail_update,
                    "failed_node": task_id,
                    "workflow_status": WorkflowStatus.FAILED,
                    "errors": [error_msg],
                }

            timer = self.metrics.start_timer(task_id, task.agent)
            start_update = workflow_service.start_task(state, task_id)

            async with sem:
                result = await asyncio.to_thread(self.executor.execute, task, adapter, state)

            task_metrics = self.metrics.record(
                timer=timer,
                success=result.success,
                token_usage=result.token_usage,
                error=result.error.message if result.error else None,
            )

            return self._build_state_update(
                state=state,
                task_id=task_id,
                result=result,
                task_metrics=task_metrics,
                start_update=start_update,
            )

        coros = [_run_one(t) for t in tasks_to_run]
        updates = await asyncio.gather(*coros)

        mega_update = {}
        fatal_failure = False
        
        for update in updates:
            for k, v in update.items():
                if k in ("running_task_ids", "completed_task_ids", "failed_task_ids"):
                    continue
                if isinstance(v, list):
                    mega_update.setdefault(k, []).extend(v)
                elif isinstance(v, dict):
                    mega_update.setdefault(k, {}).update(v)
                else:
                    mega_update[k] = v
            if update.get("failed_node"):
                fatal_failure = True

        # Recompute task ID lists perfectly from the new state.tasks + mega_update["tasks"]
        # Since running_task_ids, completed_task_ids, failed_task_ids lack operator.add,
        # we must replace them with the exact correct lists.
        final_tasks = dict(state.tasks)
        if "tasks" in mega_update:
            final_tasks.update(mega_update["tasks"])
            
        new_running = []
        new_completed = []
        new_failed = []
        
        from app.models.enums import TaskStatus
        for tid, t_dict in final_tasks.items():
            st = t_dict.get("status")
            if st == TaskStatus.RUNNING.value:
                new_running.append(tid)
            elif st == TaskStatus.COMPLETED.value:
                new_completed.append(tid)
            elif st == TaskStatus.FAILED.value:
                new_failed.append(tid)
                
        mega_update["running_task_ids"] = new_running
        mega_update["completed_task_ids"] = new_completed
        mega_update["failed_task_ids"] = new_failed

        mega_update.setdefault("metadata", {})
        current_batch = state.metadata.get("parallel_batch_number", 0) + 1
        mega_update["metadata"]["parallel_batch_number"] = current_batch
        mega_update["metadata"]["max_parallel_tasks"] = max_concurrency
        mega_update["metadata"]["concurrency_level"] = len(tasks_to_run)

        # If any task had a fatal failure, we skip the blocked tasks
        if fatal_failure and "failed_node" in mega_update:
            failed_id = mega_update["failed_node"]
            blocked_tasks = self._find_blocked_after_failure(state, failed_id, mega_update)
            for blocked_task in blocked_tasks:
                skip_upd = workflow_service.skip_task(
                    state=state,
                    task_id=blocked_task.id,
                    reason=f"Dependency '{failed_id}' failed"
                )
                if "tasks" in skip_upd:
                    mega_update.setdefault("tasks", {}).update(skip_upd["tasks"])
                if "execution_logs" in skip_upd:
                    mega_update.setdefault("execution_logs", []).extend(skip_upd.get("execution_logs", []))

        return mega_update

    def is_complete(self, state: WorkflowState) -> bool:
        """
        Return True if the workflow has no more tasks to dispatch.

        Called by route_after_execution() after each execute_task_node step.
        If True -> router sends to END. If False -> router loops back.

        Args:
            state: Current WorkflowState.

        Returns:
            True when Scheduler.get_next_ready_task() returns None.
        """
        return len(self.scheduler.get_all_ready_tasks(state)) == 0

    def get_progress(self, state: WorkflowState) -> dict[str, Any]:
        """
        Return a real-time progress snapshot of the workflow execution.

        Used by GET /api/execution/status/{workflow_id} to show live progress.
        """
        total       = len(state.tasks)
        completed   = len(state.completed_task_ids)
        failed      = len(state.failed_task_ids)
        running     = len(state.running_task_ids)
        pending     = total - completed - failed - running

        pct = round((completed / total) * 100, 1) if total > 0 else 0.0

        ready_tasks = self.scheduler.get_all_ready_tasks(state)
        blocked     = self.scheduler.get_blocked_tasks(state)

        return {
            "workflow_id":      state.workflow_id,
            "workflow_status":  state.workflow_status.value,
            "progress_pct":     pct,
            "total_tasks":      total,
            "completed_tasks":  completed,
            "failed_tasks":     failed,
            "running_tasks":    running,
            "waiting_tasks":    pending,
            "blocked_count":    len(blocked),
            "parallel_batch":   state.metadata.get("parallel_batch_number", 0),
            "ready_tasks":      [t.id for t in ready_tasks],
            "blocked_tasks":    [t.id for t in blocked],
            "current_task_ids": state.running_task_ids,
            "failed_node":      state.failed_node,
        }

    # ?? Private helpers ???????????????????????????????????????????????????????

    def _build_state_update(
        self,
        state:        WorkflowState,
        task_id:      str,
        result:       TaskExecutionResult,
        task_metrics: TaskMetrics,
        start_update: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Produce the complete partial WorkflowState update from a TaskExecutionResult.

        This is the bridge between TaskExecutionResult and WorkflowState.
        It is the ONLY place that "translates" a result into state changes.
        """
        if result.success:
            lifecycle = workflow_service.complete_task(
                state=state,
                task_id=task_id,
                output_data=result.output_data,
                actual_duration_s=result.duration_s,
                actual_token_usage=result.token_usage,
            )
            update: dict[str, Any] = {
                **start_update,
                **lifecycle,
                **result.state_updates,
                "execution_logs": result.execution_logs,
                "metadata": {
                    f"metrics_{task_id}": task_metrics.model_dump(),
                },
            }
            logger.info(
                "[engine] COMPLETED task=%s in %.1fs workflow=%s",
                task_id, result.duration_s, state.workflow_id,
            )

        else:
            error_msg = result.error.message if result.error else "Unknown error"
            lifecycle = workflow_service.fail_task(
                state=state,
                task_id=task_id,
                error_message=error_msg,
            )
            update = {
                **start_update,
                **lifecycle,
                **result.state_updates,
                "execution_logs": result.execution_logs,
                "errors":         [error_msg],
                "metadata": {
                    f"metrics_{task_id}": task_metrics.model_dump(),
                },
            }

            if result.is_fatal_failure:
                update["failed_node"]     = task_id
                update["workflow_status"] = WorkflowStatus.FAILED

                logger.error(
                    "[engine] FATAL failure task=%s workflow=%s - aborting",
                    task_id, state.workflow_id,
                )

                # Skip all tasks that were blocked by this failure
                blocked_tasks = self._find_blocked_after_failure(state, task_id, lifecycle)
                for blocked_task in blocked_tasks:
                    skip_upd = workflow_service.skip_task(
                        state=state,
                        task_id=blocked_task.id,
                        reason=f"Dependency '{task_id}' failed",
                    )
                    if "tasks" in skip_upd:
                        existing = update.get("tasks", {})
                        update["tasks"] = {**existing, **skip_upd["tasks"]}

            else:
                logger.warning(
                    "[engine] Non-fatal failure task=%s - pipeline continues",
                    task_id,
                )

        return update

    def _handle_no_ready_task(self, state: WorkflowState) -> dict[str, Any]:
        """
        Handle the case where Scheduler.get_next_ready_task() returns None.

        Two cases:
        A. Workflow complete: all tasks are in terminal states.
        B. Workflow stuck:    tasks remain in PLANNED but deps will never complete.
        """
        if self.scheduler.is_workflow_complete(state):
            final_status = (
                WorkflowStatus.FAILED
                if state.failed_node or state.failed_task_ids
                else WorkflowStatus.COMPLETED
            )
            now = datetime.now()
            logger.info(
                "[engine] Workflow %s - workflow_id=%s",
                final_status.value, state.workflow_id,
            )
            return {
                "workflow_status": final_status,
                "completed_at":    now,
                "metadata": {
                    "completed_at": now.isoformat(),
                },
            }

        # Stuck - dependency deadlock
        stuck_msg = (
            f"Workflow stuck: no tasks are READY but {len(state.tasks)} tasks remain "
            "in non-terminal states. Possible dependency cycle or missing planner output."
        )
        logger.error("[engine] %s workflow_id=%s", stuck_msg, state.workflow_id)
        return {
            "workflow_status": WorkflowStatus.FAILED,
            "errors":          [stuck_msg],
        }

    def _find_blocked_after_failure(
        self,
        state:     WorkflowState,
        failed_id: str,
        lifecycle: dict[str, Any],
    ) -> list[Task]:
        """
        Find tasks that will be blocked after the given task has failed.

        Creates a temporary state with the failed task already marked FAILED
        so get_blocked_tasks() sees the up-to-date dependency statuses.
        """
        from app.models.task import Task as TaskModel

        # Merge the lifecycle update into a temporary tasks dict
        updated_tasks = {**state.tasks, **lifecycle.get("tasks", {})}
        updated_failed = state.failed_task_ids + lifecycle.get("failed_task_ids", [])
        temp_state = state.model_copy(update={
            "tasks":           updated_tasks,
            "failed_task_ids": updated_failed,
        })
        return self.scheduler.get_blocked_tasks(temp_state)


# ?? Module-level singleton ????????????????????????????????????????????????????
# Wired with real collaborators by workflow_runner.py.
# Tests should instantiate ExecutionEngine directly with mocks.

_default_engine: Optional[ExecutionEngine] = None


def get_engine() -> ExecutionEngine:
    """
    Return the module-level ExecutionEngine singleton.

    The singleton is initialised by workflow_runner.build_engine() at import time.
    Raises RuntimeError if called before the engine has been initialised.

    Returns:
        The shared ExecutionEngine singleton.

    Raises:
        RuntimeError: If called before workflow_runner has been imported.
    """
    if _default_engine is None:
        raise RuntimeError(
            "ExecutionEngine singleton has not been initialised. "
            "Import app.execution.workflow_runner before calling get_engine()."
        )
    return _default_engine


def _set_engine(engine: ExecutionEngine) -> None:
    """
    Set the module-level singleton. Called exclusively by workflow_runner.py.

    Not part of the public API - use get_engine() for access.
    """
    global _default_engine
    _default_engine = engine
