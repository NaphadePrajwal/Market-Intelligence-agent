"""
graph/nodes.py
LangGraph node functions - the 5 nodes of the research pipeline StateGraph.

Architecture (post-migration to WorkflowState):

Each node has three responsibilities:
  1. ADAPTER: Extract the fields that agents/*.py need as a plain dict.
              Agents use dict-style access (state["user_query"]), so they
              must receive a plain dict, not a WorkflowState object.
              This adapter is the ONLY change required to keep all agent files
              completely untouched.
  2. EXECUTE: Call the corresponding agents/*.py run() function.
  3. LIFECYCLE: Use WorkflowService to transition the Task through its lifecycle
                (start -> complete/fail) and return a merged state update dict.

Design rationale:
  - Agent files (agents/*.py) are NOT modified - they receive adapter dicts.
  - WorkflowService functions return partial dicts - nodes spread them into
    their return value so LangGraph can merge them cleanly.
  - Nodes return ONLY the fields they modified (partial updates).
    LangGraph merges these into the existing WorkflowState via reducers.
  - Business logic (LLM calls, prompts, tools) lives ONLY in agents/*.py.
    Nodes remain thin orchestrators: adapter + execute + lifecycle.

Node contract:  (state: WorkflowState) -> dict[str, Any]
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import app.agents.planner    as planner_agent
from app.models.enums import WorkflowStatus
from app.models.workflow import WorkflowState
from app.services import workflow_service


# ?? Node functions ????????????????????????????????????????????????????????????

def planner_node(state: WorkflowState) -> dict[str, Any]:
    """
    Planner node - initialise pipeline metadata and create all Task objects.

    Entry point of the StateGraph. Makes no LLM call.

    Steps:
      1. Build adapter dict for planner_agent (unchanged).
      2. Call planner_agent.run() -> gets metadata, logs.
      3. Create all 5 pipeline Task objects via WorkflowService.
      4. Return merged partial state update.

    Args:
        state: Initial WorkflowState with user_query set.

    Returns:
        Partial state dict: tasks, planner_output, metadata, workflow_status, logs.
    """
    now = datetime.now()
    
    if state.tasks:
        return {}

    # 1. Adapter dict - planner_agent uses dict access
    agent_ctx: dict[str, Any] = {
        "user_query": state.user_query,
        "memory_context": state.memory_context,
        "task_status": {},
    }

    # 2. Call existing planner agent (completely unchanged)
    agent_result = planner_agent.run(agent_ctx)

    # 3. Create pipeline tasks via WorkflowService (dynamically from LLM output)
    planner_output = agent_result.get("planner_output", {})
    plan_data = planner_output
    
    # If planning failed completely, we still want to record the planner task that failed
    if not plan_data or not plan_data.get("tasks"):
        # Fallback empty plan in case of critical error, just to register the planner task
        plan_data = {"tasks": []}

    metadata = agent_result.get("metadata", {})
    duration_s = metadata.get("planning_duration_s", 2.0)
    
    pipeline_tasks = workflow_service.create_tasks_from_plan(
        plan_data=plan_data,
        topic=state.user_query,
        planner_duration_s=duration_s,
    )

    # 4. Mark planner_task as completed (or failed if node failed)
    elapsed = (datetime.now() - now).total_seconds()
    from app.models.task import Task
    planner_task_raw = pipeline_tasks.get("planner_task", {})
    
    workflow_status = WorkflowStatus.PLANNING
    failed_node = agent_result.get("failed_node")
    
    if planner_task_raw:
        planner_task = Task(**planner_task_raw)
        planner_task = planner_task.start()
        
        if failed_node:
            error_msg = agent_result.get("errors", ["Unknown planning error"])[0]
            planner_task = planner_task.fail(error_msg)
            workflow_status = WorkflowStatus.FAILED
        else:
            planner_task = planner_task.complete(
                output_data={"topic": state.user_query},
                actual_duration_s=elapsed,
            )
            workflow_status = WorkflowStatus.EXECUTING
            
        pipeline_tasks["planner_task"] = planner_task.model_dump()

    return {
        "tasks":           pipeline_tasks,                          # merge reducer
        "planner_output":  planner_output,
        "metadata":        metadata,                                # merge reducer
        "workflow_status": workflow_status,
        "failed_node":     failed_node,
        "errors":          agent_result.get("errors", []),
        "started_at":      now,
        "completed_task_ids": ["planner_task"] if not failed_node else [],
        "failed_task_ids": ["planner_task"] if failed_node else [],
        "execution_logs":  agent_result.get("execution_logs", []), # add reducer
        "execution_history": [
            f"[{now.isoformat()}] {'FAIL' if failed_node else 'COMPLETE'} planner_task ({elapsed:.1f}s)"
        ],
    }

