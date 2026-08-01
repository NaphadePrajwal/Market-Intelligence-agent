"""
execution/scheduler.py
Dependency-aware Task Scheduler for the Dynamic Execution Engine.

Design rationale:

1. Pure dependency resolution (no hardcoded order):
   The scheduler never says "run research first, then analysis."
   It says "run any task whose dependencies are all COMPLETED."
   The correct sequential order emerges naturally from the dependency graph
   defined in each Task.depends_on field - set by the Planner.

2. Priority-based selection:
   When multiple tasks are ready (today: only in theory; future: real with
   parallel execution), the scheduler selects the highest-priority task.
   Priority ordering: CRITICAL > HIGH > MEDIUM > LOW.
   Tie-breaking: earlier created_at wins (FIFO within same priority).

3. Designed for parallel execution:
   get_all_ready_tasks() returns ALL ready tasks, not just one.
   Today, ExecutionEngine calls get_next_ready_task() (picks one).
   Future parallel executor will call get_all_ready_tasks() and run N tasks
   concurrently - no scheduler changes required.

4. No state mutation:
   The scheduler only READS WorkflowState. It never modifies tasks.
   WorkflowService handles all state transitions.

5. Stuck workflow detection:
   is_workflow_complete() checks if ALL tasks are in terminal states.
   get_blocked_tasks() identifies tasks that are PLANNED but have a
   FAILED/CANCELLED dependency - they will never become ready.
   The engine uses this to skip blocked tasks and detect deadlocks.
"""

from __future__ import annotations

from typing import Any, Optional

from app.models.enums import Priority, TaskStatus
from app.models.task import Task
from app.models.workflow import WorkflowState


# Priority ordering: lower number = higher priority
_PRIORITY_RANK: dict[Priority, int] = {
    Priority.CRITICAL: 0,
    Priority.HIGH:     1,
    Priority.MEDIUM:   2,
    Priority.LOW:      3,
}

# States in which a task can be considered for execution
_EXECUTABLE_STATUSES: frozenset[TaskStatus] = frozenset({
    TaskStatus.PLANNED,
    TaskStatus.READY,
})

# Terminal states: tasks in these states will never execute (or re-execute)
_TERMINAL_STATUSES: frozenset[TaskStatus] = frozenset({
    TaskStatus.COMPLETED,
    TaskStatus.FAILED,
    TaskStatus.SKIPPED,
    TaskStatus.CANCELLED,
})

# States that block a workflow from completing
_BLOCKING_STATUSES: frozenset[TaskStatus] = frozenset({
    TaskStatus.PLANNED,
    TaskStatus.READY,
    TaskStatus.RUNNING,
    TaskStatus.RETRYING,
})


class Scheduler:
    """
    Dependency-aware task scheduler.

    Scans WorkflowState.tasks on each call and returns tasks that are
    ready to execute - those in PLANNED/READY status with all dependencies
    in COMPLETED status.

    The scheduler is stateless: it only reads WorkflowState and returns
    Task objects. It never modifies state.

    Usage:
        scheduler = Scheduler()
        next_task = scheduler.get_next_ready_task(state)
        if next_task is None:
            if scheduler.is_workflow_complete(state):
                # Workflow done
            else:
                # Workflow stuck (deadlock/failed deps)
    """

    def get_next_ready_task(self, state: WorkflowState) -> Optional[Task]:
        """
        Return the single highest-priority READY task, or None.

        "Ready" means:
          1. status ? {PLANNED, READY}
          2. All task IDs in task.depends_on have status == COMPLETED

        When multiple tasks are ready, selects highest Priority.
        Tie-breaking: earliest created_at (FIFO).

        Args:
            state: Current WorkflowState.

        Returns:
            The next Task to execute, or None if no tasks are ready.
        """
        candidates = self.get_all_ready_tasks(state)
        if not candidates:
            return None
        return min(
            candidates,
            key=lambda t: (
                _PRIORITY_RANK.get(t.priority, 99),
                t.created_at,
            ),
        )

    def get_all_ready_tasks(self, state: WorkflowState) -> list[Task]:
        """
        Return ALL tasks that are currently ready to execute.

        Used by future parallel executors that can consume multiple tasks
        simultaneously. Today's sequential engine calls get_next_ready_task()
        which delegates here.

        Args:
            state: Current WorkflowState.

        Returns:
            List of ready Tasks (may be empty). Not sorted - caller sorts.
        """
        ready: list[Task] = []
        for raw in state.tasks.values():
            task = _deserialise_task(raw)
            if self._is_task_ready(task, state):
                ready.append(task)
        return ready

    def is_workflow_complete(self, state: WorkflowState) -> bool:
        """
        Return True if the workflow has no more work to do.

        A workflow is complete when EVERY task is in a terminal state
        (COMPLETED, FAILED, SKIPPED, or CANCELLED). Note: "complete"
        does NOT mean "successful" - it means "nothing more can run."

        Use state.failed_task_ids or state.failed_node to determine success.

        Args:
            state: Current WorkflowState.

        Returns:
            True when no task is in a non-terminal state.
        """
        if not state.tasks:
            return True
        for raw in state.tasks.values():
            task = _deserialise_task(raw)
            if task.status not in _TERMINAL_STATUSES:
                return False
        return True

    def get_blocked_tasks(self, state: WorkflowState) -> list[Task]:
        """
        Return tasks that are PLANNED/READY but blocked by a failed dependency.

        These tasks will never become executable. The engine uses this to:
        - Mark them SKIPPED (clean termination).
        - Detect dependency deadlocks.

        A task is blocked if:
        - It is in PLANNED or READY status, AND
        - At least one of its depends_on task IDs is in a failure terminal state
          (FAILED, CANCELLED, or SKIPPED).

        Args:
            state: Current WorkflowState.

        Returns:
            List of Tasks that are permanently blocked.
        """
        blocked: list[Task] = []
        for raw in state.tasks.values():
            task = _deserialise_task(raw)
            if task.status not in _EXECUTABLE_STATUSES:
                continue
            if self._has_failed_dependency(task, state):
                blocked.append(task)
        return blocked

    def get_execution_order(self, state: WorkflowState) -> list[str]:
        """
        Return the expected execution order of tasks as a list of task IDs.

        Performs a topological sort of the dependency graph.
        Useful for validation, debugging, and displaying a planned execution
        sequence in the UI before the engine actually runs.

        Args:
            state: WorkflowState with tasks populated by the planner.

        Returns:
            Ordered list of task IDs in dependency-safe execution order.
            Returns an empty list if there are no tasks or a cycle is detected.
        """
        all_tasks = {
            task_id: _deserialise_task(raw)
            for task_id, raw in state.tasks.items()
        }

        visited: set[str] = set()
        order: list[str] = []

        def visit(task_id: str, path: set[str]) -> bool:
            if task_id in path:
                return False  # Cycle detected
            if task_id in visited:
                return True
            path = path | {task_id}
            task = all_tasks.get(task_id)
            if task is None:
                return True
            for dep_id in task.depends_on:
                if not visit(dep_id, path):
                    return False  # Cycle in dependency
            visited.add(task_id)
            order.append(task_id)
            return True

        for task_id in all_tasks:
            visit(task_id, set())

        return order

    # ?? Private helpers ???????????????????????????????????????????????????????

    def _is_task_ready(self, task: Task, state: WorkflowState) -> bool:
        """
        Return True if the task can be dispatched for execution right now.

        Conditions (all must hold):
        1. Task status ? {PLANNED, READY}.
        2. For every dep_id in task.depends_on:
           a. dep_id exists in state.tasks.
           b. dep_task.status == COMPLETED.

        If any dependency is FAILED/CANCELLED/SKIPPED, the task is NOT ready
        (it is blocked - get_blocked_tasks() will identify it).
        """
        if task.status not in _EXECUTABLE_STATUSES:
            return False

        for dep_id in task.depends_on:
            dep_raw = state.tasks.get(dep_id)
            if dep_raw is None:
                # Dependency not yet in state (planner hasn't created it yet)
                return False
            dep_task = _deserialise_task(dep_raw)
            if dep_task.status != TaskStatus.COMPLETED:
                return False

        return True

    def _has_failed_dependency(self, task: Task, state: WorkflowState) -> bool:
        """
        Return True if any of this task's dependencies are in a failure state.

        Failure states: FAILED, CANCELLED, SKIPPED.
        A task with a failed dependency can never become ready - it is blocked.
        """
        _failure_states = frozenset({
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
            TaskStatus.SKIPPED,
        })
        for dep_id in task.depends_on:
            dep_raw = state.tasks.get(dep_id)
            if dep_raw is None:
                continue
            dep_task = _deserialise_task(dep_raw)
            if dep_task.status in _failure_states:
                return True
        return False


# ?? Module-level singleton ????????????????????????????????????????????????????

_default_scheduler: Scheduler = Scheduler()


def get_scheduler() -> Scheduler:
    """Return the module-level Scheduler singleton used by the execution engine."""
    return _default_scheduler


# ?? Private utility ???????????????????????????????????????????????????????????

def _deserialise_task(raw: Any) -> Task:
    """
    Safely deserialise a task from whatever form it is stored in.

    WorkflowState.tasks stores tasks as plain dicts (via Task.model_dump())
    for LangGraph compatibility. This utility handles both dict and Task object
    inputs without the caller needing to check.

    Args:
        raw: A Task instance or a dict produced by Task.model_dump().

    Returns:
        A Task instance.

    Raises:
        TypeError: If raw is neither a Task nor a dict.
    """
    if isinstance(raw, Task):
        return raw
    if isinstance(raw, dict):
        return Task(**raw)
    raise TypeError(
        f"Cannot deserialise Task from {type(raw).__name__}. "
        "Expected Task or dict."
    )
