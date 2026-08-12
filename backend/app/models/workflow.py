"""
models/workflow.py
WorkflowState - the single source of truth for the entire pipeline execution.

This model replaces the ad-hoc GraphState TypedDict used in previous versions.
It is the LangGraph StateGraph state type, passed between every node.

Design rationale:

1. Pydantic BaseModel (not TypedDict):
   Provides field validation, automatic serialisation, type coercion,
   and rich IDE support. LangGraph 0.2.x supports Pydantic state natively.
   model_dump() enables future persistence (Redis, Postgres) without schema changes.

2. LangGraph reducers via Annotated:
   Fields that accumulate across nodes (logs, errors, history) use
   Annotated[list[str], operator.add] - LangGraph appends rather than replaces.
   Fields that merge dicts (tasks, metadata) use Annotated[dict, _merge_dicts]
   so each node contributes its slice without overwriting other nodes' data.

3. Backward-compatible pipeline fields:
   All scalar pipeline fields (research_results, generated_charts, etc.) keep
   the same names as the previous GraphState. This means agent/*.py files
   can continue to work via the adapter pattern without any changes.

4. Task collection:
   The `tasks` field stores Task dicts (JSON-serialisable). The _merge_dicts
   reducer ensures node updates are merged, not replaced. WorkflowService
   functions handle deserialisation (dict -> Task) where needed.

5. Extensibility:
   New pipeline stages add new Task entries to `tasks`. New scalar fields
   for future features (e.g. rag_context, memory_snapshot) can be added
   without changing any existing node logic.
"""

from __future__ import annotations

import operator
from datetime import datetime
from typing import Annotated, Any, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import WorkflowStatus


# ?? Reducer helpers (used as LangGraph annotation metadata) ??????????????????

def _merge_dicts(a: dict, b: dict) -> dict:
    """
    Merge dict b into dict a (b takes precedence on key conflicts).

    Used as a LangGraph reducer for dict fields so that each node can
    contribute its slice of the dict without replacing what other nodes wrote.

    Examples:
        tasks: node 1 writes {"research_task": {...}},
               node 2 writes {"analysis_task": {...}},
               result: {"research_task": {...}, "analysis_task": {...}}
    """
    return {**a, **b}


# ?? WorkflowState ?????????????????????????????????????????????????????????????

class WorkflowState(BaseModel):
    """
    The single source of truth for a complete workflow execution.

    Passed between every LangGraph node. Each node receives the full state,
    performs its work, and returns a PARTIAL dict update. LangGraph merges
    the update into the existing state using the reducer annotations defined
    on each field.

    Scalar fields use replace semantics (LangGraph default).
    List fields annotated with operator.add use append semantics.
    Dict fields annotated with _merge_dicts use merge semantics.

    Field Groups
    ------------
    IDENTITY     : workflow_id, user_query, research_goal
    PLANNER      : planner_output
    TASK LAYER   : tasks, completed/running/failed task lists, current_task_id
    PIPELINE     : research_results, generated_charts, report_draft, etc.
    TRACKING     : execution_history, execution_logs, errors (append-only)
    STATUS       : workflow_status, failed_node
    METADATA     : metadata (merge-only dict), timestamps
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # ?? Identity ??????????????????????????????????????????????????????????????
    workflow_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description=(
            "Universally unique identifier for this workflow execution. "
            "Immutable after creation. Used to look up workflow state in the registry."
        ),
    )
    user_query: str = Field(
        description="Original research topic submitted by the user.",
    )
    research_goal: str = Field(
        default="",
        description=(
            "Planner-enriched restatement of the research goal. "
            "May differ from user_query once the Planner node runs."
        ),
    )

    # ?? Planner output ????????????????????????????????????????????????????????
    planner_output: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Lightweight metadata produced by the Planner node: topic, model, "
            "pipeline stage list, validated_at timestamp. Not the dynamic plan."
        ),
    )

    # ?? Task collection ???????????????????????????????????????????????????????
    tasks: Annotated[dict[str, Any], _merge_dicts] = Field(
        default_factory=dict,
        description=(
            "Maps task_id -> serialised Task dict. "
            "Uses _merge_dicts reducer: each node adds/updates its own task "
            "without overwriting tasks written by other nodes. "
            "Deserialise with Task(**tasks[task_id]) when needed."
        ),
    )
    completed_task_ids: list[str] = Field(
        default_factory=list,
        description="Ordered list of task IDs that have reached COMPLETED status.",
    )
    running_task_ids: list[str] = Field(
        default_factory=list,
        description="Task IDs currently in RUNNING status (typically at most one).",
    )
    
    # ?? Document & Hybrid RAG (F-23) ??????????????????????????????????????????
    uploaded_documents: list[dict[str, Any]] = Field(
        default_factory=list,
        description="List of document metadata objects provided by the user for this workflow.",
    )
    retrieved_chunks: list[dict[str, Any]] = Field(
        default_factory=list,
        description="List of document chunks retrieved from ChromaDB.",
    )
    retrieval_scores: list[float] = Field(
        default_factory=list,
        description="Similarity scores corresponding to retrieved chunks.",
    )
    retrieval_metadata: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Metadata of the retrieved chunks (document names, pages, etc).",
    )
    document_context: str = Field(
        default="",
        description="String block containing all retrieved document text for injection.",
    )
    hybrid_context: str = Field(
        default="",
        description="String block containing merged Web Research + Memory + Documents.",
    )

    failed_task_ids: list[str] = Field(
        default_factory=list,
        description="Task IDs that reached FAILED status.",
    )
    current_task_id: Optional[str] = Field(
        default=None,
        description="The task_id of the task currently being executed, or None.",
    )

    # ?? Pipeline data (backward-compatible with previous GraphState names) ????
    research_results: str = Field(
        default="",
        description="Full raw intelligence briefing from the Research node.",
    )
    extracted_metrics: str = Field(
        default="",
        description="Chart generation status/description from the Analysis node.",
    )
    generated_charts: bool = Field(
        default=False,
        description="True when the chart PNG was successfully saved to disk.",
    )
    chart_status: str = Field(
        default="",
        description="Human-readable result of chart generation.",
    )
    report_draft: str = Field(
        default="",
        description="First-draft markdown report from the Writer node.",
    )
    editor_critique: str = Field(
        default="",
        description="Editor output: 'APPROVED' or structured revision bullets.",
    )
    final_report: str = Field(
        default="",
        description="Publication-ready markdown report (post-revision if needed).",
    )
    saved_path: str = Field(
        default="",
        description="Absolute filesystem path to the persisted .md report file.",
    )

    # ?? Reflection & Quality tracking ??????????????????????????????????????????
    reflection_score: Optional[int] = Field(
        default=None,
        description="Most recent reflection quality score (0-100).",
    )
    reflection_feedback: Annotated[list[str], operator.add] = Field(
        default_factory=list,
        description="Accumulated feedback notes from the reflection agent.",
    )
    reflection_history: Annotated[list[dict[str, Any]], operator.add] = Field(
        default_factory=list,
        description="Historical reflection evaluations and their structured feedback.",
    )
    reflection_cycles: int = Field(
        default=0,
        description="Number of reflection evaluation cycles completed.",
    )
    quality_status: str = Field(
        default="PENDING",
        description="Current quality gate status (PENDING, REWRITE, PASS).",
    )
    writer_revisions: int = Field(
        default=0,
        description="Number of revisions the writer has completed.",
    )
    improvement_log: Annotated[list[str], operator.add] = Field(
        default_factory=list,
        description="Log of specific improvements made across cycles.",
    )

    # ?? Verification & Fact Checking ???????????????????????????????????????????
    verification_score: Optional[int] = Field(
        default=None,
        description="Most recent factual verification score (0-100).",
    )

    confidence_score: Optional[int] = Field(
        default=None,
        description="Confidence score for the factual claims in the report (0-100).",
    )

    # ?? Learning & Analytics ??????????????????????????????????????????????????
    analytics: dict[str, Any] = Field(
        default_factory=dict,
        description="Generated analytics for the workflow.",
    )
    performance_metrics: dict[str, Any] = Field(
        default_factory=dict,
        description="Detailed metrics across agents/LLMs.",
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="Autonomous recommendations generated from historical data.",
    )
    learning_summary: str = Field(
        default="",
        description="Summary of what the system learned from this workflow execution.",
    )

    verification_status: str = Field(
        default="PENDING",
        description="Current verification gate status (PENDING, REWRITE, PASS).",
    )
    # Removed dangling lines
    trust_score: Optional[int] = Field(
        default=None,
        description="Final combined reliability metric.",
    )

    # ?? Human-in-the-Loop (HITL) ???????????????????????????????????????????????
    approval_status: str = Field(
        default="PENDING",
        description="Status of human review (PENDING, APPROVED, REJECTED, REVISION_REQUESTED).",
    )
    reviewer: Optional[str] = Field(
        default=None,
        description="Identifier of the human reviewer who made the decision.",
    )
    review_comments: Optional[str] = Field(
        default=None,
        description="Comments left by the human reviewer.",
    )
    approval_timestamp: Optional[datetime] = Field(
        default=None,
        description="Wall-clock time when the approval decision was made.",
    )
    approval_history: Annotated[list[dict[str, Any]], operator.add] = Field(
        default_factory=list,
        description="Historical log of all review actions taken on this workflow.",
    )
    revision_requested: bool = Field(
        default=False,
        description="Flag indicating if the reviewer requested a revision loop.",
    )
    revision_reason: Optional[str] = Field(
        default=None,
        description="Reason provided for the revision request.",
    )

    # ?? LLM Routing & Observability tracking ??????????????????????????????????
    llm_routing_metadata: Annotated[list[dict[str, Any]], operator.add] = Field(
        default_factory=list,
        description="Metadata tracking which provider/model was used for each agent.",
    )
    source_quality_score: Optional[int] = Field(
        default=None,
        description="Aggregate credibility score of the sources used (0-100).",
    )
    verified_claims: int = Field(
        default=0,
        description="Number of factual claims successfully verified.",
    )
    failed_claims: int = Field(
        default=0,
        description="Number of unsupported or false claims detected.",
    )
    hallucination_count: int = Field(
        default=0,
        description="Number of detected hallucinations (fake facts, broken URLs).",
    )
    verification_feedback: Annotated[list[str], operator.add] = Field(
        default_factory=list,
        description="Accumulated issues and recommendations from the verification agent.",
    )
    verification_history: Annotated[list[dict[str, Any]], operator.add] = Field(
        default_factory=list,
        description="Historical verification evaluations and metrics.",
    )
    verification_cycles: int = Field(
        default=0,
        description="Number of verification evaluation cycles completed.",
    )

    # ?? Memory & Context ???????????????????????????????????????????????????????
    retrieved_memories: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Historical workflow memory records retrieved for context.",
    )
    memory_context: str = Field(
        default="",
        description="Stringified context summarizing past research injected into agents.",
    )
    memory_similarity_scores: list[float] = Field(
        default_factory=list,
        description="Similarity scores of retrieved memories.",
    )
    memory_count: int = Field(
        default=0,
        description="Number of memories retrieved.",
    )
    memory_storage_status: str = Field(
        default="PENDING",
        description="Status of the final memory archive (PENDING, SAVED, FAILED).",
    )

    # ?? Append-only execution tracking ????????????????????????????????????????
    execution_history: Annotated[list[str], operator.add] = Field(
        default_factory=list,
        description=(
            "High-level event log: 'START task_id', 'COMPLETE task_id (12.3s)'. "
            "One entry per task lifecycle transition. "
            "Uses operator.add reducer - never replaced, only extended."
        ),
    )
    execution_logs: Annotated[list[str], operator.add] = Field(
        default_factory=list,
        description=(
            "Detailed timestamped log lines from every node. "
            "Format: '[ISO-8601] [node_name] message'. "
            "Uses operator.add reducer - accumulates across all nodes."
        ),
    )
    errors: Annotated[list[str], operator.add] = Field(
        default_factory=list,
        description=(
            "Non-fatal and fatal error messages from any node. "
            "Non-fatal (e.g. chart failure) stored here without aborting pipeline. "
            "Fatal errors also set failed_node. "
            "Uses operator.add reducer - never replaced, only extended."
        ),
    )

    # ?? Status ????????????????????????????????????????????????????????????????
    workflow_status: WorkflowStatus = Field(
        default=WorkflowStatus.CREATED,
        description="Top-level lifecycle stage of this workflow execution.",
    )
    failed_node: Optional[str] = Field(
        default=None,
        description=(
            "Set to the node name string when a fatal failure occurs. "
            "Inspected by route_after_node() to short-circuit the graph to END. "
            "None while the pipeline is healthy."
        ),
    )

    # ?? Metadata (merge-only dict) ????????????????????????????????????????????
    metadata: Annotated[dict[str, Any], _merge_dicts] = Field(
        default_factory=dict,
        description=(
            "Pipeline metadata enriched by multiple nodes. "
            "Planner writes: started_at, topic, model. "
            "Editor writes: completed_at, word_count, editor_approved. "
            "Uses _merge_dicts reducer - nodes add keys, never erase others."
        ),
    )

    # ?? Timestamps ????????????????????????????????????????????????????????????
    created_at: datetime = Field(
        default_factory=datetime.now,
        description="Wall-clock time when this WorkflowState was initialised.",
    )
    started_at: Optional[datetime] = Field(
        default=None,
        description="Wall-clock time when the first node began execution.",
    )
    completed_at: Optional[datetime] = Field(
        default=None,
        description="Wall-clock time when the final node finished.",
    )

    # ?? Scheduling & Templates ????????????????????????????????????????????????
    template_id: Optional[str] = Field(
        default=None,
        description="ID of the workflow template if this execution was spawned from a template."
    )
    template_name: Optional[str] = Field(
        default=None,
        description="Name of the workflow template."
    )
    trigger_type: Optional[str] = Field(
        default="manual",
        description="Trigger type: manual, scheduled, api_trigger, etc."
    )
    schedule_id: Optional[str] = Field(
        default=None,
        description="ID of the schedule if this was a scheduled execution."
    )
    execution_source: Optional[str] = Field(
        default="api",
        description="Source of the execution: api, scheduler, webhook, etc."
    )
