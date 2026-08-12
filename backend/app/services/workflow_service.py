"""
services/workflow_service.py
Pure-function service layer for creating and managing WorkflowState.

Design rationale:

1. Pure functions (no class instance state):
   Every function takes a WorkflowState explicitly and returns either a new
   WorkflowState or a partial state update dict. This makes functions:
   - Trivially testable (no setup/teardown, no mocks needed)
   - Thread-safe (no shared mutable state)
   - Dependency-injection-friendly (pass state, get result)
   - Composable in LangGraph nodes (return dicts directly)

2. Partial state update dicts:
   Functions that end in _task() (start_task, complete_task, fail_task) return
   partial dicts, not full WorkflowState objects. LangGraph merges these dicts
   into the existing state automatically. Nodes can spread them into their
   return values: return {**start_task(state, task_id), "research_results": ...}

3. Task serialisation:
   Tasks are stored in WorkflowState.tasks as plain dicts (model_dump()) for
   LangGraph compatibility. Service functions that read tasks always call
   _get_task_obj() which handles both dict and Task object input safely.

4. Deterministic task IDs:
   The five standard pipeline tasks use fixed string IDs ("research_task", etc.)
   rather than UUIDs. This makes node-to-task association simple and readable.
   Future dynamic tasks (parallel agents, reflection loops) should use UUIDs.

5. No agent execution:
   This service only manages workflow STATE. It creates, updates, and reads
   task/workflow objects. It never calls LLMs, runs tools, or invokes agents.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Optional

from app.models.enums import AgentType, Priority, TaskStatus, WorkflowStatus
from app.models.task import ExecutionMetadata, Task
from app.models.workflow import WorkflowState


# ?? Private helpers ???????????????????????????????????????????????????????????

def _get_task_obj(raw: Any) -> Task:
    """
    Deserialise a task from whatever form it's stored in.

    WorkflowState.tasks stores tasks as plain dicts (via model_dump()) for
    LangGraph serialisation compatibility. This helper always returns a Task.
    """
    if isinstance(raw, Task):
        return raw
    if isinstance(raw, dict):
        return Task(**raw)
    raise TypeError(f"Cannot deserialise Task from {type(raw).__name__}")


def _now_iso() -> str:
    """Return the current time as an ISO-8601 string for log entries."""
    return datetime.now().isoformat()


# ?? Factory functions ?????????????????????????????????????????????????????????

def create_workflow(topic: str) -> WorkflowState:
    """
    Initialise a fresh WorkflowState for the given research topic.

    Args:
        topic: The raw user query string.

    Returns:
        A WorkflowState with workflow_id set, metadata initialised,
        and workflow_status=CREATED. No tasks are created yet - call
        create_pipeline_tasks() separately and include in planner_node return.
    """
    now = datetime.now()
    return WorkflowState(
        user_query=topic,
        started_at=now,
        metadata={
            "topic":      topic,
            "started_at": now.isoformat(),
            "model":      os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        },
    )


def create_task(
    agent: AgentType,
    title: str,
    description: str,
    task_id: Optional[str] = None,
    priority: Priority = Priority.MEDIUM,
    depends_on: Optional[list[str]] = None,
    estimated_duration_s: Optional[float] = None,
    estimated_token_usage: Optional[int] = None,
    tags: Optional[list[str]] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> Task:
    """
    Factory function for creating a single Task with all fields populated.

    Args:
        agent:                  Which AgentType will execute this task.
        title:                  Short human-readable name.
        description:            Full mandate and intent of the task.
        task_id:                Optional fixed ID. Defaults to UUID4.
        priority:               Scheduling priority. Defaults to MEDIUM.
        depends_on:             Task IDs that must complete before this runs.
        estimated_duration_s:   Planner's wall-clock estimate in seconds.
        estimated_token_usage:  Planner's token estimate.
        tags:                   Free-form labels.
        metadata:               Extensible key-value extra fields.

    Returns:
        A Task in PLANNED status with all fields set.
    """
    return Task(
        id=task_id or Task().id,  # UUID4 default if not specified
        title=title,
        description=description,
        agent=agent,
        priority=priority,
        depends_on=depends_on or [],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=estimated_duration_s,
            estimated_token_usage=estimated_token_usage,
        ),
        tags=tags or [],
        metadata=metadata or {},
    )


def create_tasks_from_plan(
    plan_data: dict[str, Any],
    topic: str,
    planner_duration_s: float = 2.0,
    planner_tokens: int = 0,
) -> dict[str, Any]:
    """
    Create Task objects from the dynamically generated LLM workflow plan.

    Args:
        plan_data: The JSON output from the Planner Agent (WorkflowPlan dict).
        topic: The research topic (used for the planner_task description).
        planner_duration_s: How long planning took.
        planner_tokens: How many tokens planning used.

    Returns:
        dict[task_id, Task.model_dump()] - serialised task objects.
    """
    tasks: dict[str, Any] = {}

    # 1. Manually add the planner task (since it already ran and generated this plan)
    tasks["planner_task"] = Task(
        id="planner_task",
        title="Dynamic Strategic Planning",
        description=f"Analyse the research topic '{topic}' and generate a dynamic execution DAG.",
        agent=AgentType.PLANNER,
        priority=Priority.HIGH,
        depends_on=[],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=planner_duration_s,
            estimated_token_usage=planner_tokens,
        ),
        tags=["initialization", "planning", "dynamic"],
    ).model_dump()

    # 2. Iterate over generated tasks and convert them
    task_configs = plan_data.get("tasks", [])
    for tc in task_configs:
        task_id = tc["task_id"]
        
        # Merge expected inputs/outputs/tools into metadata
        meta = tc.get("metadata", {})
        meta["expected_inputs"] = tc.get("expected_inputs", "")
        meta["expected_outputs"] = tc.get("expected_outputs", "")
        meta["required_tools"] = tc.get("required_tools", [])
        meta["workflow_position"] = tc.get("workflow_position", "")
        
        tasks[task_id] = Task(
            id=task_id,
            title=tc["title"],
            description=tc["description"],
            agent=AgentType(tc["assigned_agent"]),
            priority=Priority(tc["priority"]),
            # We enforce that all dynamic tasks depend on the planner task implicitly
            # (since planner must finish before any of them start).
            # If the LLM didn't specify dependencies, it depends ONLY on the planner.
            # Otherwise, it depends on planner + the specified dependencies.
            depends_on=["planner_task"] + tc.get("dependencies", []),
            execution_metadata=ExecutionMetadata(
                estimated_duration_s=tc.get("estimated_duration_s", 60.0),
                estimated_token_usage=tc.get("estimated_token_usage", 1000),
            ),
            tags=tc.get("tags", []),
            metadata=meta,
        ).model_dump()

    # ?? INJECT REFLECTION, VERIFICATION & APPROVAL AGENTS ??
    # Identify all writer tasks in the generated plan
    writer_task_ids = [tid for tid, t in tasks.items() if t.get("agent") == AgentType.WRITER or t.get("agent") == AgentType.WRITER.value]
    
    for writer_id in writer_task_ids:
        reflection_id = f"reflection_for_{writer_id}"
        verification_id = f"verification_for_{writer_id}"
        approval_id = f"approval_for_{writer_id}"
        
        # 1. Create a Reflection task that depends on the Writer
        tasks[reflection_id] = Task(
            id=reflection_id,
            title="Autonomous Quality Reflection",
            description="Evaluate the writer's report draft against rigorous quality standards.",
            agent=AgentType.REFLECTION,
            priority=Priority.HIGH,
            depends_on=[writer_id],
            execution_metadata=ExecutionMetadata(
                estimated_duration_s=30.0,
                estimated_token_usage=1500,
            ),
            tags=["quality", "reflection"],
            metadata={"workflow_position": "quality_gate"}
        ).model_dump()

        # 2. Create a Verification task that depends on Reflection
        tasks[verification_id] = Task(
            id=verification_id,
            title="Autonomous Factual Verification",
            description="Fact-check the report, validate sources, and detect hallucinations.",
            agent=AgentType.VERIFICATION,
            priority=Priority.HIGH,
            depends_on=[reflection_id],
            execution_metadata=ExecutionMetadata(
                estimated_duration_s=45.0,
                estimated_token_usage=2000,
            ),
            tags=["quality", "verification", "fact-check"],
            metadata={"workflow_position": "verification_gate"}
        ).model_dump()
        
        # 3. Create an Approval task (HITL) that depends on Verification
        tasks[approval_id] = Task(
            id=approval_id,
            title="Human-in-the-Loop Review",
            description="Gatekeeper for manual human approval before proceeding.",
            agent=AgentType.APPROVAL,
            priority=Priority.CRITICAL,
            depends_on=[verification_id],
            execution_metadata=ExecutionMetadata(
                estimated_duration_s=0.1,  # Fast execution, pauses state
                estimated_token_usage=0,
            ),
            tags=["approval", "hitl", "gatekeeper"],
            metadata={"workflow_position": "approval_gate"}
        ).model_dump()
        
        # 4. Update any downstream tasks to depend on Approval instead of Writer
        for tid, t_dict in tasks.items():
            if tid in [reflection_id, verification_id, approval_id]:
                continue
            if writer_id in t_dict.get("depends_on", []):
                t_dict["depends_on"] = [
                    dep if dep != writer_id else approval_id
                    for dep in t_dict["depends_on"]
                ]

    return tasks


def create_pipeline_tasks(topic: str) -> dict[str, Any]:
    """
    Create all five standard sequential pipeline tasks.

    Returns a dict suitable for directly merging into WorkflowState.tasks
    (via the _merge_dicts reducer). Each key is a deterministic task_id.

    Task dependency graph (sequential):
        planner_task -> research_task -> analysis_task -> writer_task -> editor_task

    Args:
        topic: The research topic (used in task descriptions).

    Returns:
        dict[task_id, Task.model_dump()] - serialised task objects.
    """
    tasks: dict[str, Any] = {}

    tasks["planner_task"] = Task(
        id="planner_task",
        title="Strategic Pipeline Initialisation",
        description=(
            f"Analyse the research topic '{topic}', validate the query, "
            "initialise pipeline metadata, and set up the task execution plan."
        ),
        agent=AgentType.PLANNER,
        priority=Priority.HIGH,
        depends_on=[],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=2.0,
            estimated_token_usage=0,
        ),
        tags=["initialization", "planning", "metadata"],
    ).model_dump()

    tasks["research_task"] = Task(
        id="research_task",
        title="Market Intelligence Gathering",
        description=(
            f"Exhaustive multi-source web research on '{topic}'. "
            "Minimum 10-15 distinct facts, 5 live sources, source URLs included."
        ),
        agent=AgentType.RESEARCH,
        priority=Priority.CRITICAL,
        depends_on=["planner_task"],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=150.0,
            estimated_token_usage=8000,
        ),
        tags=["research", "web-search", "scraping", "intelligence"],
    ).model_dump()

    tasks["analysis_task"] = Task(
        id="analysis_task",
        title="Quantitative Data Analysis & Chart Generation",
        description=(
            "Extract numerical trends and statistics from research data. "
            "Generate matplotlib Python script, execute in subprocess, "
            "save chart PNG to frontend/public/charts/market_trend.png."
        ),
        agent=AgentType.ANALYSIS,
        priority=Priority.HIGH,
        depends_on=["research_task"],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=60.0,
            estimated_token_usage=4000,
        ),
        tags=["data-analysis", "visualization", "matplotlib", "non-fatal"],
        metadata={"fatal_on_failure": False},
    ).model_dump()

    tasks["writer_task"] = Task(
        id="writer_task",
        title="Executive Intelligence Report Drafting",
        description=(
            "Transform raw research briefing into a structured executive report. "
            "Minimum 1,500-2,000 words in 6 mandatory markdown sections. "
            "Embed chart image reference if chart was generated."
        ),
        agent=AgentType.WRITER,
        priority=Priority.CRITICAL,
        depends_on=["research_task", "analysis_task"],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=90.0,
            estimated_token_usage=6000,
        ),
        tags=["writing", "report", "markdown", "executive"],
    ).model_dump()

    tasks["editor_task"] = Task(
        id="editor_task",
        title="Editorial Review & Final Publication",
        description=(
            "Zero-tolerance critique of first draft. "
            "If approved: fast-path to persistence. "
            "If revisions required: rewrite flagged sections, then persist. "
            "Final step: save report to backend/reports/ as .md file."
        ),
        agent=AgentType.EDITOR,
        priority=Priority.HIGH,
        depends_on=["writer_task"],
        execution_metadata=ExecutionMetadata(
            estimated_duration_s=60.0,
            estimated_token_usage=5000,
        ),
        tags=["editing", "quality-control", "persistence", "publication"],
    ).model_dump()

    return tasks


# ?? Task lifecycle management (return partial state update dicts) ?????????????

def start_task(state: WorkflowState, task_id: str) -> dict[str, Any]:
    """
    Transition a task to RUNNING status.

    Returns a partial state update dict suitable for spreading into a
    LangGraph node's return value.

    Args:
        state:   Current WorkflowState.
        task_id: ID of the task to start.

    Returns:
        Partial dict: tasks, running_task_ids, current_task_id, execution_history.
        Empty dict if task_id not found (safe no-op).
    """
    raw = state.tasks.get(task_id)
    if raw is None:
        return {}

    task = _get_task_obj(raw).start()

    return {
        "tasks":            {task_id: task.model_dump()},
        "running_task_ids": state.running_task_ids + [task_id],
        "current_task_id":  task_id,
        "workflow_status":  WorkflowStatus.EXECUTING,
        "execution_history": [
            f"[{_now_iso()}] START {task_id} ({task.agent.value})"
        ],
    }


def complete_task(
    state: WorkflowState,
    task_id: str,
    output_data: dict[str, Any],
    actual_duration_s: float,
    actual_token_usage: Optional[int] = None,
) -> dict[str, Any]:
    """
    Transition a task to COMPLETED status and record its output.

    Args:
        state:               Current WorkflowState.
        task_id:             ID of the task to complete.
        output_data:         Structured results from the agent.
        actual_duration_s:   Measured wall-clock duration in seconds.
        actual_token_usage:  Total tokens used (if available).

    Returns:
        Partial dict: tasks, running_task_ids, completed_task_ids,
                      current_task_id, execution_history.
    """
    raw = state.tasks.get(task_id)
    if raw is None:
        return {}

    task = _get_task_obj(raw).complete(
        output_data=output_data,
        actual_duration_s=actual_duration_s,
        actual_token_usage=actual_token_usage,
    )

    new_running = [tid for tid in state.running_task_ids if tid != task_id]

    return {
        "tasks":                {task_id: task.model_dump()},
        "running_task_ids":     new_running,
        "completed_task_ids":   state.completed_task_ids + [task_id],
        "current_task_id":      None,
        "execution_history": [
            f"[{_now_iso()}] COMPLETE {task_id} ({actual_duration_s:.1f}s)"
        ],
    }


def fail_task(
    state: WorkflowState,
    task_id: str,
    error_message: str,
) -> dict[str, Any]:
    """
    Transition a task to FAILED status and record the error.

    Args:
        state:          Current WorkflowState.
        task_id:        ID of the task to fail.
        error_message:  Exception or error description.

    Returns:
        Partial dict: tasks, running_task_ids, failed_task_ids,
                      current_task_id, execution_history.
    """
    raw = state.tasks.get(task_id)
    if raw is None:
        return {}

    task = _get_task_obj(raw).fail(error_message)
    new_running = [tid for tid in state.running_task_ids if tid != task_id]

    return {
        "tasks":             {task_id: task.model_dump()},
        "running_task_ids":  new_running,
        "failed_task_ids":   state.failed_task_ids + [task_id],
        "current_task_id":   None,
        "execution_history": [
            f"[{_now_iso()}] FAIL {task_id}: {error_message[:120]}"
        ],
    }


def skip_task(state: WorkflowState, task_id: str, reason: str) -> dict[str, Any]:
    """
    Transition a task to SKIPPED status.

    Used when a dependency has failed and this task cannot run.

    Args:
        state:   Current WorkflowState.
        task_id: ID of the task to skip.
        reason:  Why this task is being skipped.

    Returns:
        Partial dict: tasks, execution_history.
    """
    raw = state.tasks.get(task_id)
    if raw is None:
        return {}

    task = _get_task_obj(raw).skip(reason)

    return {
        "tasks":             {task_id: task.model_dump()},
        "execution_history": [
            f"[{_now_iso()}] SKIP {task_id}: {reason[:120]}"
        ],
    }


# ?? Query functions ???????????????????????????????????????????????????????????

def get_task(state: WorkflowState, task_id: str) -> Optional[Task]:
    """
    Retrieve a Task object from the workflow state by ID.

    Args:
        state:   Current WorkflowState.
        task_id: The task to retrieve.

    Returns:
        Task object, or None if not found.
    """
    raw = state.tasks.get(task_id)
    if raw is None:
        return None
    return _get_task_obj(raw)


def get_tasks_by_status(state: WorkflowState, status: TaskStatus) -> list[Task]:
    """
    Return all tasks matching the given status.

    Args:
        state:  Current WorkflowState.
        status: The TaskStatus to filter by.

    Returns:
        List of matching Task objects (may be empty).
    """
    result: list[Task] = []
    for raw in state.tasks.values():
        task = _get_task_obj(raw)
        if task.status == status:
            result.append(task)
    return result


def get_all_tasks(state: WorkflowState) -> list[Task]:
    """Return all tasks in the workflow as Task objects."""
    return [_get_task_obj(raw) for raw in state.tasks.values()]


# ?? Reporting ?????????????????????????????????????????????????????????????????

def get_summary(state: WorkflowState) -> dict[str, Any]:
    """
    Generate a lightweight WorkflowSummary dict.

    Suitable for the GET /api/workflow/{workflow_id} endpoint response.

    Returns:
        Dict matching the WorkflowSummary schema.
    """
    all_tasks = get_all_tasks(state)
    by_status = {s.value: 0 for s in TaskStatus}
    for t in all_tasks:
        by_status[t.status.value] += 1

    duration_s: Optional[float] = None
    if state.started_at and state.completed_at:
        duration_s = (state.completed_at - state.started_at).total_seconds()
    elif state.started_at:
        duration_s = (datetime.now() - state.started_at).total_seconds()

    return {
        "workflow_id":       state.workflow_id,
        "user_query":        state.user_query,
        "workflow_status":   state.workflow_status.value,
        "total_tasks":       len(all_tasks),
        "completed":         len(state.completed_task_ids),
        "failed":            len(state.failed_task_ids),
        "running":           len(state.running_task_ids),
        "pending":           by_status.get(TaskStatus.PLANNED.value, 0),
        "tasks":             [t.to_summary() for t in all_tasks],
        "created_at":        state.created_at.isoformat(),
        "started_at":        state.started_at.isoformat() if state.started_at else None,
        "completed_at":      state.completed_at.isoformat() if state.completed_at else None,
        "total_duration_s":  duration_s,
        "errors":            state.errors,
        "final_report":      state.final_report or None,
        "reflection_score":  state.reflection_score,
        "quality_status":    state.quality_status,
        "reflection_cycles": state.reflection_cycles,
        "writer_revisions":  state.writer_revisions,
        "verification_score": state.verification_score,
        "verification_status": state.verification_status,
        "hallucination_count": state.hallucination_count,
        "confidence_score":  state.confidence_score,
        "trust_score":       state.trust_score,
        "llm_routing_metadata": state.llm_routing_metadata,
        "source_quality_score": state.source_quality_score,
        "verified_claims":   state.verified_claims,
        "failed_claims":     state.failed_claims,
        "verification_cycles": state.verification_cycles,
        "memory_count":      state.memory_count,
        "memory_storage_status": state.memory_storage_status,
        "retrieved_memories": state.retrieved_memories,
        "memory_similarity_scores": state.memory_similarity_scores,
        "retrieval_metadata": state.retrieval_metadata,
    }


def get_statistics(state: WorkflowState) -> dict[str, Any]:
    """
    Generate detailed ExecutionStats for a completed workflow.

    Suitable for the GET /api/workflow/{workflow_id}/metrics endpoint response.

    Returns:
        Dict matching the ExecutionStats schema.
    """
    all_tasks = get_all_tasks(state)
    by_status = {s.value: 0 for s in TaskStatus}
    by_agent: dict[str, dict[str, Any]] = {}
    total_tokens = 0
    longest_task: Optional[str] = None
    fastest_task: Optional[str] = None
    longest_s = 0.0
    fastest_s = float("inf")
    planning_time_s = 0.0

    deps_map: dict[tuple[str, ...], int] = {}

    for task in all_tasks:
        by_status[task.status.value] += 1
        agent_key = task.agent.value
        dur = task.execution_metadata.actual_duration_s or 0.0
        tok = task.execution_metadata.actual_token_usage or 0
        total_tokens += tok
        
        if task.id == "planner_task" or task.agent.value == "planner":
            planning_time_s = dur

        by_agent.setdefault(agent_key, {"duration_s": 0.0, "tokens": 0, "status": task.status.value})
        by_agent[agent_key]["duration_s"] = dur
        by_agent[agent_key]["tokens"] = tok
        by_agent[agent_key]["status"] = task.status.value

        if dur > longest_s and task.status == TaskStatus.COMPLETED:
            longest_s = dur
            longest_task = task.title
        if 0 < dur < fastest_s and task.status == TaskStatus.COMPLETED:
            fastest_s = dur
            fastest_task = task.title

        # Track dependencies for parallelizable count
        if task.depends_on:
            deps_key = tuple(sorted(task.depends_on))
            deps_map[deps_key] = deps_map.get(deps_key, 0) + 1

    parallelizable_task_count = sum(count for count in deps_map.values() if count > 1)

    total_s: float = 0.0
    if state.started_at and state.completed_at:
        total_s = (state.completed_at - state.started_at).total_seconds()
    elif state.started_at:
        total_s = (datetime.now() - state.started_at).total_seconds()

    return {
        "workflow_id":       state.workflow_id,
        "planning_time_s":   planning_time_s,
        "execution_time_s":  total_s,
        "token_usage":       total_tokens,
        "model_used":        state.metadata.get("model", "unknown"),
        "agent_count":       len(by_agent),
        "task_count":        len(all_tasks),
        "parallelizable_task_count": parallelizable_task_count,
        "completed_tasks":   by_status.get(TaskStatus.COMPLETED.value, 0),
        "failed_tasks":      by_status.get(TaskStatus.FAILED.value, 0),
        "total_duration_s":  total_s,
        "total_token_usage": total_tokens,
        "tasks_by_status":   by_status,
        "tasks_by_agent":    by_agent,
        "longest_task":      longest_task,
        "fastest_task":      fastest_task,
        "chart_generated":   state.generated_charts,
        "editor_approved":   state.metadata.get("editor_approved", False),
        "word_count":        state.metadata.get("word_count", 0),
        "failed_node":       state.failed_node,
        "error_count":       len(state.errors),
    }
