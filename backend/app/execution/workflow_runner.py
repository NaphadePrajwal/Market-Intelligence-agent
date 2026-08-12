"""
execution/workflow_runner.py
Dynamic LangGraph graph powered by the ExecutionEngine.

This module is the single wiring point for the entire Dynamic Execution Engine:

1. AGENT REGISTRATION:
   Defines one AgentAdapter per pipeline agent and registers all of them in
   the module-level AgentRegistry. This is the ONLY file that imports agent
   modules - all other execution/ files are agent-agnostic.

2. ENGINE CONSTRUCTION:
   Builds the ExecutionEngine by wiring Scheduler + AgentRegistry + TaskExecutor
   + MetricsCollector via constructor injection (full DI, fully testable).

3. LANGGRAPH INTEGRATION:
   Defines the execute_task_node function and route_after_execution router.
   Builds the dynamic StateGraph:
       START -> planner_node -> execute_task_node (loop) route_after_execution -> END

4. PUBLIC ENTRY POINT:
   run_dynamic_research_graph(topic) is the single callable for external callers
   (FastAPI main.py). Signature mirrors run_market_research_graph() in graph/graph.py
   for drop-in compatibility.

Architecture decisions:

- Existing planner_node from graph/nodes.py is reused unchanged. The planner
  creates all Task objects with depends_on relationships that the Scheduler uses.

- Each agent adapter maps:
    context_builder:  WorkflowState -> dict (what the agent reads)
    output_keys:      list[str]     (what the agent is allowed to write back)
  These two fields are the complete contract between an agent and the workflow.

- execute_task_node executes ONE task per LangGraph step.
  route_after_execution loops back until is_complete() returns True.
  This gives LangGraph full visibility into every task execution for
  checkpointing, streaming, and human-in-the-loop insertion points.

- The dynamic_research_graph is compiled once at module import.
  The execution engine singleton is also initialised at import time.
  Both are ready before the first HTTP request.

- Workflow registry (same as graph.py):
  Completed WorkflowState objects stored in _dynamic_workflow_registry for
  GET /api/workflow/* API access.
"""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional
from uuid import uuid4

from langgraph.graph import StateGraph, END

from app.graph.nodes import planner_node          # existing planner - not modified
from app.graph.router import route_after_node      # existing fatal-failure router
from app.graph.memory_nodes import memory_storage_node
from app.graph.retrieval_nodes import hybrid_retrieval_node
from app.models.enums import AgentType, WorkflowStatus
from app.models.task import Task
from app.models.workflow import WorkflowState
from app.services.workflow_service import create_workflow

# ?? Execution layer imports ???????????????????????????????????????????????????
from app.execution.agent_registry import AgentAdapter, AgentRegistry, get_registry
from app.execution.scheduler import Scheduler, get_scheduler
from app.execution.executor import TaskExecutor, get_executor
from app.execution.execution_metrics import MetricsCollector
from app.execution.execution_engine import ExecutionEngine, _set_engine, get_engine

# ?? Agent module imports (only here - all other execution/ files are agent-agnostic) ??
import app.agents.researcher as researcher_agent
import app.agents.analyst    as analyst_agent
import app.agents.writer     as writer_agent
import app.agents.reflection as reflection_agent
import app.agents.verification as verification_agent
import app.agents.approval_manager as approval_manager
import app.agents.editor     as editor_agent

logger = logging.getLogger(__name__)

# ??????????????????????????????????????????????????????????????????????????????
# SECTION 1 - Agent Adapters
# Each adapter defines:
#   context_builder: what WorkflowState fields the agent needs as input
#   output_keys:     which output fields map back to WorkflowState
#   is_fatal_on_failure: whether failure aborts the pipeline
# ??????????????????????????????????????????????????????????????????????????????

def _research_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the research agent's input context.
    """
    return {
        "user_query":       state.user_query,
        "research_results": state.research_results,
        "generated_charts": state.generated_charts,
        "memory_context":   state.memory_context,
        "task_status":      {},
    }


def _analysis_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the analysis agent's input context.
    """
    return {
        "user_query":       state.user_query,
        "research_results": state.research_results,
        "generated_charts": state.generated_charts,
        "task_status":      {},
    }


def _writer_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the writer agent's input context.
    """
    return {
        "user_query":       state.user_query,
        "research_results": state.research_results,
        "generated_charts": state.generated_charts,
        "task_status":      {},
    }


def _reflection_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the reflection agent's input context.
    """
    return {
        "user_query":       state.user_query,
        "report_draft":     state.report_draft,
        "reflection_cycles": state.reflection_cycles,
        "current_task_id":  task.id,
        "all_tasks":        state.tasks,
        "task_status":      {},
    }


def _verification_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the verification agent's input context.
    """
    return {
        "user_query":       state.user_query,
        "research_results": state.research_results,
        "report_draft":     state.report_draft,
        "verification_cycles": state.verification_cycles,
        "current_task_id":  task.id,
        "all_tasks":        state.tasks,
        "task_status":      {},
    }


def _approval_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the approval manager's input context.
    """
    return {
        "user_query": state.user_query,
        "verification_score": state.verification_score,
        "hallucination_count": state.hallucination_count,
        "revision_requested": state.revision_requested,
    }


def _editor_context(task: Task, state: WorkflowState) -> dict[str, Any]:
    """
    Build the editor agent's input context.
    """
    return {
        "user_query":       state.user_query,
        "research_results": state.research_results,
        "report_draft":     state.report_draft,
        "task_status":      {},
    }


# ?? Adapter definitions ???????????????????????????????????????????????????????

_RESEARCH_ADAPTER = AgentAdapter(
    agent_type=AgentType.RESEARCH,
    run_fn=researcher_agent.run,
    context_builder=_research_context,
    output_keys=["research_results"],
    is_fatal_on_failure=True,
    description=(
        "Multi-source web intelligence gatherer. "
        "Uses DuckDuckGo search + BeautifulSoup scraper. "
        "Produces research_results markdown text."
    ),
)

_ANALYSIS_ADAPTER = AgentAdapter(
    agent_type=AgentType.ANALYSIS,
    run_fn=analyst_agent.run,
    context_builder=_analysis_context,
    output_keys=["generated_charts", "chart_status", "extracted_metrics"],
    is_fatal_on_failure=False,
    description=(
        "Quantitative data analyst. "
        "Extracts numerical trends from research and generates matplotlib charts. "
        "Non-fatal: chart failure is logged but pipeline continues."
    ),
)

_WRITER_ADAPTER = AgentAdapter(
    agent_type=AgentType.WRITER,
    run_fn=writer_agent.run,
    context_builder=_writer_context,
    output_keys=["report_draft"],
    is_fatal_on_failure=True,
    description=(
        "Executive report writer. "
        "Produces a structured first-draft markdown report from research findings."
    ),
)

_REFLECTION_ADAPTER = AgentAdapter(
    agent_type=AgentType.REFLECTION,
    run_fn=reflection_agent.run,
    context_builder=_reflection_context,
    output_keys=[
        "reflection_score", "quality_status", "reflection_cycles", "writer_revisions",
        "reflection_feedback", "improvement_log", "reflection_history", "tasks"
    ],
    is_fatal_on_failure=True,
    description=(
        "Autonomous Quality Evaluator. "
        "Evaluates the writer's draft and conditionally spawns new writer tasks if quality is low."
    ),
)

_VERIFICATION_ADAPTER = AgentAdapter(
    agent_type=AgentType.VERIFICATION,
    run_fn=verification_agent.run,
    context_builder=_verification_context,
    output_keys=[
        "verification_score", "verification_status", "verification_cycles", "writer_revisions",
        "confidence_score", "trust_score", "source_quality_score",
        "verified_claims", "failed_claims", "hallucination_count",
        "verification_feedback", "verification_history", "tasks"
    ],
    is_fatal_on_failure=True,
    description=(
        "Autonomous Factual Verifier. "
        "Evaluates the drafted report for hallucinations and factual accuracy against research results."
    ),
)

_APPROVAL_ADAPTER = AgentAdapter(
    agent_type=AgentType.APPROVAL,
    run_fn=approval_manager.run,
    context_builder=_approval_context,
    output_keys=["approval_status", "workflow_status", "revision_requested", "execution_logs"],
    is_fatal_on_failure=True,
    description=(
        "Human-in-the-Loop Gatekeeper. "
        "Evaluates verification metrics and pauses the workflow for human approval if required."
    ),
)

_EDITOR_ADAPTER = AgentAdapter(
    agent_type=AgentType.EDITOR,
    run_fn=editor_agent.run,
    context_builder=_editor_context,
    output_keys=["editor_critique", "final_report", "saved_path", "metadata"],
    is_fatal_on_failure=True,
    description=(
        "Senior editor. "
        "Reviews and polishes the writer's draft, saves the final report to disk. "
        "Produces the final_report and saved_path returned to the API caller."
    ),
)


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 2 - Registry Population
# ??????????????????????????????????????????????????????????????????????????????

def _populate_registry(registry: AgentRegistry) -> None:
    """
    Register all pipeline agent adapters in the given registry.
    """
    registry.register(AgentType.RESEARCH,   _RESEARCH_ADAPTER)
    registry.register(AgentType.ANALYSIS,   _ANALYSIS_ADAPTER)
    registry.register(AgentType.WRITER,     _WRITER_ADAPTER)
    registry.register(AgentType.REFLECTION, _REFLECTION_ADAPTER)
    registry.register(AgentType.VERIFICATION, _VERIFICATION_ADAPTER)
    registry.register(AgentType.APPROVAL,   _APPROVAL_ADAPTER)
    registry.register(AgentType.EDITOR,     _EDITOR_ADAPTER)

    logger.info(
        "[workflow_runner] Registered %d agents: %s",
        len(registry),
        [a.value for a in registry.list_registered()],
    )


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 3 - Engine Construction (Dependency Injection)
# ??????????????????????????????????????????????????????????????????????????????

def build_engine(registry: Optional[AgentRegistry] = None) -> ExecutionEngine:
    """
    Build and return a fully wired ExecutionEngine.

    Full Dependency Injection:
        Scheduler()       <- pure, no deps
        registry          <- passed in or uses default singleton
        MetricsCollector  <- stateless, no deps
        TaskExecutor      <- receives MetricsCollector
        ExecutionEngine   <- receives all above

    Args:
        registry: Optional AgentRegistry to use. Defaults to module singleton.
                  Tests pass a fresh registry with mocks.

    Returns:
        A fully wired, ready-to-use ExecutionEngine.
    """
    resolved_registry  = registry or get_registry()
    scheduler          = Scheduler()
    metrics_collector  = MetricsCollector()
    executor           = TaskExecutor(metrics_collector=metrics_collector)
    engine             = ExecutionEngine(
        scheduler=scheduler,
        registry=resolved_registry,
        executor=executor,
        metrics_collector=metrics_collector,
    )
    logger.info("[workflow_runner] ExecutionEngine constructed")
    return engine


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 4 - LangGraph Node and Router
# ??????????????????????????????????????????????????????????????????????????????

def execute_task_node(state: WorkflowState) -> dict[str, Any]:
    """
    LangGraph node function - executes ALL ready tasks concurrently per graph step.

    Called by LangGraph on each iteration of the execution loop.
    Delegates entirely to ExecutionEngine.run_ready_tasks().

    Design: One batch of tasks per LangGraph step.
    This means LangGraph captures state after EVERY batch execution, enabling:
    - Fine-grained checkpointing
    - Live streaming of progress
    - Per-batch observability in LangGraph Studio

    Args:
        state: Current WorkflowState.

    Returns:
        Partial state update dict for LangGraph to merge.
    """
    engine = get_engine()
    return asyncio.run(engine.run_ready_tasks(state))


def route_after_execution(state: WorkflowState) -> Literal["continue", "end", "pause"]:
    """
    Conditional edge function after execute_task_node.

    Routes:
    - "end"      -> WorkflowState.failed_node is set (fatal failure)
    - "end"      -> ExecutionEngine.is_complete() returns True (all tasks done)
    - "continue" -> More tasks remain -> loop back to execute_task_node

    Args:
        state: WorkflowState after the most recent task execution.

    Returns:
        "continue" to loop, "end" to terminate.
    """
    # Fatal failure always short-circuits to END
    if state.failed_node:
        logger.info(
            "[router] Fatal failure at node=%s -> routing to END", state.failed_node
        )
        return "end"

    # HITL Pause
    if state.workflow_status == WorkflowStatus.WAITING_APPROVAL:
        logger.info("[router] Paused for HITL approval -> routing to END (pause)")
        return "pause"

    # Check if engine has more tasks to run
    engine = get_engine()
    if engine.is_complete(state):
        logger.info("[router] All tasks complete -> routing to END")
        return "end"

    logger.debug("[router] Tasks remaining -> looping back to execute_task_node")
    return "continue"


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 5 - Dynamic LangGraph Graph Construction
# ??????????????????????????????????????????????????????????????????????????????

def build_dynamic_graph():
    """
    Construct and compile the dynamic execution StateGraph.

    Graph shape:
        START
          v
        planner_node          (existing node from graph/nodes.py - unchanged)
          v (route_after_node: checks failed_node from planner)
        execute_task_node     (NEW: dispatches one task per step)
          v ^ (route_after_execution: loops until complete or failed)
          END

    Key differences from the static research_graph in graph/graph.py:
    - Static:  5 hardcoded nodes (research -> analysis -> writer -> editor)
    - Dynamic: 1 node (execute_task_node) that runs in a loop, picking tasks
               dynamically based on dependency resolution from the Planner output

    The Planner node is SHARED between both graphs - same function,
    same logic, same Task creation. The execution strategy differs.

    Returns:
        A compiled LangGraph CompiledStateGraph.
    """
    workflow: StateGraph = StateGraph(WorkflowState)

    # ?? Nodes ?????????????????????????????????????????????????????????????????
    workflow.add_node("hybrid_retrieval", hybrid_retrieval_node)
    workflow.add_node("planner",      planner_node)
    workflow.add_node("execute_task", execute_task_node)
    workflow.add_node("memory_storage", memory_storage_node)

    # ?? Entry point ????????????????????????????????????????????????????????????
    workflow.set_entry_point("hybrid_retrieval")
    workflow.add_edge("hybrid_retrieval", "planner")

    # ?? Planner -> execute_task (with fatal failure short-circuit) ?????????????
    workflow.add_conditional_edges(
        "planner",
        route_after_node,            # existing router from graph/router.py
        {"continue": "execute_task", "end": "memory_storage"},
    )

    # ?? Execution loop: execute_task -> route -> execute_task (or END) ??????????
    workflow.add_conditional_edges(
        "execute_task",
        route_after_execution,
        {"continue": "execute_task", "end": "memory_storage", "pause": END},
    )
    
    # ?? Memory storage -> END
    workflow.add_edge("memory_storage", END)

    compiled = workflow.compile()
    logger.info("[workflow_runner] dynamic_research_graph compiled")
    return compiled


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 6 - Module Initialisation (runs at import time)
# ??????????????????????????????????????????????????????????????????????????????

# Populate the default registry with all pipeline agents
_populate_registry(get_registry())

# Build the engine singleton and make it available via get_engine()
_set_engine(build_engine())

# Compile the dynamic graph singleton
dynamic_research_graph = build_dynamic_graph()


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 7 - Workflow Registry (in-memory storage for completed workflows)
# ??????????????????????????????????????????????????????????????????????????????

_MAX_REGISTRY_SIZE: int = 50
_dynamic_workflow_registry: OrderedDict[str, WorkflowState] = OrderedDict()


def _register_dynamic_workflow(state: WorkflowState) -> None:
    """Store a completed WorkflowState in the dynamic workflow registry."""
    if len(_dynamic_workflow_registry) >= _MAX_REGISTRY_SIZE:
        _dynamic_workflow_registry.popitem(last=False)  # LRU eviction
    _dynamic_workflow_registry[state.workflow_id] = state


def get_dynamic_workflow(workflow_id: str) -> Optional[WorkflowState]:
    """
    Retrieve a WorkflowState from the dynamic workflow registry.

    Returns None if the workflow_id is not found.

    Args:
        workflow_id: UUID returned in the POST /api/research/dynamic response.

    Returns:
        WorkflowState if found, None otherwise.
    """
    return _dynamic_workflow_registry.get(workflow_id)


# ??????????????????????????????????????????????????????????????????????????????
# SECTION 8 - Public Entry Point
# ??????????????????????????????????????????????????????????????????????????????

def start_dynamic_research_graph(topic: str) -> str:
    """
    Start the dynamic research pipeline in a non-blocking manner.
    Creates the initial state, registers it, and returns the workflow_id.
    The caller is expected to run `_run_graph_streaming(workflow_id)` in a background thread.
    """
    initial_state: WorkflowState = create_workflow(topic)
    
    logger.info(
        "[dynamic_runner] Starting pipeline - workflow_id=%s topic=%r engine=dynamic",
        initial_state.workflow_id, topic,
    )
    
    _register_dynamic_workflow(initial_state)
    return initial_state.workflow_id


def _run_graph_streaming(workflow_id: str) -> None:
    """
    Execute the research graph and stream state updates to the registry in real-time.
    Intended to be run in a background thread pool.
    """
    from app.services.analytics_service import process_workflow_completion
    state = get_dynamic_workflow(workflow_id)
    if not state:
        logger.error("[dynamic_runner] Workflow %s not found in registry", workflow_id)
        return

    try:
        # Stream the graph execution, updating the registry at each node step
        for raw_state in dynamic_research_graph.stream(state.model_dump(), stream_mode="values"):
            current_state = WorkflowState.model_validate(raw_state)
            _register_dynamic_workflow(current_state)
            
        # Graph execution completed successfully
        final_state = get_dynamic_workflow(workflow_id)
        if final_state and final_state.errors:
            for err in final_state.errors:
                logger.warning("[dynamic_runner] Pipeline error: %s", err)

        if final_state and final_state.failed_node:
            error_detail = "; ".join(final_state.errors) if final_state.errors else "Unknown failure"
            logger.error(
                "[dynamic_runner] Pipeline failed at '%s': %s",
                final_state.failed_node, error_detail
            )
            from app.models.enums import WorkflowStatus
            updated = final_state.model_copy(update={
                "workflow_status": WorkflowStatus.FAILED
            })
            updated = process_workflow_completion(updated)
            _register_dynamic_workflow(updated)
        else:
            logger.info(
                "[dynamic_runner] Pipeline complete - workflow_id=%s words=%s engine=dynamic",
                workflow_id,
                final_state.metadata.get("word_count", "unknown") if final_state else "unknown",
            )
            if final_state:
                from app.models.enums import WorkflowStatus
                if final_state.workflow_status != WorkflowStatus.WAITING_APPROVAL:
                    updated = final_state.model_copy(update={
                        "workflow_status": WorkflowStatus.COMPLETED
                    })
                    updated = process_workflow_completion(updated)
                    _register_dynamic_workflow(updated)
                else:
                    logger.info("[dynamic_runner] Pipeline paused for human approval.")
            
    except Exception as exc:
        logger.exception("[dynamic_runner] Unexpected background thread exception: %s", exc)
        # Attempt to mark the workflow as failed
        err_state = get_dynamic_workflow(workflow_id)
        if err_state:
            from app.models.enums import WorkflowStatus
            updated = err_state.model_copy(update={
                "workflow_status": WorkflowStatus.FAILED,
                "errors": err_state.errors + [f"Unhandled background thread exception: {exc}"]
            })
            updated = process_workflow_completion(updated)
            _register_dynamic_workflow(updated)
