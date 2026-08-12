"""
models/enums.py
All reusable enumerations for the workflow orchestration system.

Design rationale:
    Using str-based enums (str, Enum) so that:
    1. Pydantic serialises them as plain strings in JSON responses.
    2. LangGraph state dicts can include them without special encoding.
    3. Direct string comparison works: status == "completed".
    4. They are human-readable in logs and debug output.

    Extensibility:
    New values (e.g. WAITING_DEPENDENCY, DEBOUNCING) can be added to any
    enum without changing any existing code - just add the new member.
"""

from __future__ import annotations

from enum import Enum


# ?? Task lifecycle ????????????????????????????????????????????????????????????

class TaskStatus(str, Enum):
    """
    Tracks the lifecycle of a single Task through the pipeline.

    Transitions:
        PLANNED -> READY -> RUNNING -> COMPLETED
                                  -> FAILED -> RETRYING -> RUNNING (loop)
        PLANNED -> SKIPPED
        PLANNED/READY/RUNNING -> CANCELLED
        RUNNING -> WAITING_APPROVAL (future: human-in-the-loop)
    """
    PLANNED          = "planned"           # Created by planner, not yet runnable
    READY            = "ready"             # All dependencies satisfied
    RUNNING          = "running"           # Agent is actively executing
    COMPLETED        = "completed"         # Successful execution, output stored
    FAILED           = "failed"            # Unrecoverable error
    RETRYING         = "retrying"          # Temporary failure, will retry
    WAITING_APPROVAL = "waiting_approval"  # Paused for human review (future)
    SKIPPED          = "skipped"           # Bypassed due to dependency failure
    CANCELLED        = "cancelled"         # Externally terminated


# ?? Execution priority ????????????????????????????????????????????????????????

class Priority(str, Enum):
    """
    Relative priority of a Task within the workflow.

    Used for future parallel scheduling and resource allocation.
    In the current sequential pipeline, all tasks execute in fixed order
    regardless of priority. Priority guides future dynamic schedulers.

    Ordering: LOW < MEDIUM < HIGH < CRITICAL
    """
    LOW      = "low"       # Background, non-urgent
    MEDIUM   = "medium"    # Standard (default)
    HIGH     = "high"      # Time-sensitive
    CRITICAL = "critical"  # Must-succeed; failure aborts the workflow


# ?? Workflow lifecycle ????????????????????????????????????????????????????????

class WorkflowStatus(str, Enum):
    """
    Tracks the top-level lifecycle of a complete Workflow execution.

    Transitions:
        CREATED -> PLANNING -> EXECUTING -> COMPLETED
                                       -> FAILED
        Any state -> CANCELLED (external termination)
    """
    CREATED   = "created"   # WorkflowState initialised, no nodes have run
    PLANNING  = "planning"  # Planner node is active
    EXECUTING = "executing" # At least one non-planner node is active
    WAITING_APPROVAL = "waiting_approval" # Paused for human review (HITL)
    COMPLETED = "completed" # All tasks done, report saved
    FAILED    = "failed"    # At least one fatal task failure, pipeline aborted
    CANCELLED = "cancelled" # Externally stopped


# ?? Agent identity ????????????????????????????????????????????????????????????

class AgentType(str, Enum):
    """
    Canonical identifier for each agent in the pipeline.

    Used to:
    - Tag Task.agent so dashboards show which agent ran each task.
    - Route future multi-LLM configurations (e.g. ANALYSIS uses GPT-4o for code).
    - Enable agent-level filtering in ExecutionStats and API responses.
    """
    PLANNER  = "planner"   # Pipeline initialiser (no LLM in current impl)
    RESEARCH = "research"  # Lead Market Research Specialist
    ANALYSIS = "analysis"  # Lead Quantitative Data Analyst
    WRITER   = "writer"    # Executive Writer
    REFLECTION = "reflection" # Autonomous quality evaluator
    VERIFICATION = "verification" # Factual verification and hallucination detection
    APPROVAL = "approval"  # Human-in-the-loop gatekeeper
    EDITOR   = "editor"    # Senior Editorial Director
