"""
agents/planner.py
Dynamic LLM Planner agent module.

Design rationale:
    This agent acts as the "brain" of the system, dynamically breaking down the user query
    into an optimized execution graph of tasks with dependencies, parallelization opportunities,
    and specific tool assignments.
    It returns a structured WorkflowPlan using Pydantic, which the Execution Engine then
    converts into Task objects and schedules according to the dependency DAG.
"""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from app.graph.state import GraphState
from app.models.enums import AgentType, Priority

# ?? Schemas ???????????????????????????????????????????????????????????????????

class TaskConfig(BaseModel):
    """Pydantic model representing a single generated task."""
    task_id: str = Field(description="Unique identifier for the task, e.g. 'research_tesla', 'analyze_financials'")
    title: str = Field(description="Short human-readable title for the task")
    description: str = Field(description="Full mandate and intent of the task. Be highly specific about what the agent needs to do.")
    assigned_agent: AgentType = Field(description="The type of agent to assign to this task")
    priority: Priority = Field(description="The execution priority of this task")
    dependencies: list[str] = Field(description="List of task_ids that MUST complete before this task can start. For independent parallel tasks, leave this empty.")
    expected_inputs: str = Field(description="What information this task expects to receive from its dependencies")
    expected_outputs: str = Field(description="What output this task is expected to produce")
    required_tools: list[str] = Field(description="Tools required, e.g., 'DuckDuckGo Search', 'Web Scraping', 'Matplotlib'")
    estimated_duration_s: float = Field(description="Estimated wall-clock duration in seconds", default=0.0)
    estimated_token_usage: int = Field(description="Estimated LLM token usage", default=0)
    tags: list[str] = Field(description="Free-form tags for categorization")
    metadata: dict[str, str] = Field(description="Additional task metadata", default_factory=dict)
    workflow_position: str = Field(description="The logical position in the workflow, e.g., 'parallel_research', 'merge_analysis', 'final_review'")

class WorkflowPlan(BaseModel):
    """Pydantic model representing the entire dynamically generated workflow."""
    tasks: list[TaskConfig] = Field(description="The list of all tasks forming the DAG")
    planning_confidence: float = Field(description="Confidence score between 0.0 and 1.0 of how well the plan covers the user request")


# ?? System Prompts ????????????????????????????????????????????????????????????

PLANNER_PROMPT = """You are a Principal AI Architect and Research Manager.
Your job is to analyze the user's research request and design an optimized execution plan (Directed Acyclic Graph of tasks).

AVAILABLE AGENTS:
- 'research' (Lead Market Research Specialist)
- 'analysis' (Lead Quantitative Data Analyst)
- 'writer' (Executive Writer)
- 'editor' (Senior Editorial Director)

RULES:
1. Break down complex goals into smaller, logical tasks.
2. Avoid unnecessary tasks. Only plan what is required to fulfill the user's query.
3. Correctly map dependencies. If Task B needs data from Task A, B must depend on A.
4. IDENTIFY PARALLEL TASKS. If tasks can be done independently (e.g., researching two different companies), give them NO dependencies or the same shared root dependency.
5. Choose the most appropriate agent for each task.
6. Specify required tools (e.g., 'DuckDuckGo Search', 'BeautifulSoup', 'Python Execution', 'Matplotlib').
7. Ensure exactly ONE final task generates the ultimate output (usually an 'editor' or 'writer').
8. All `dependencies` must reference valid `task_id`s defined in your output.

Example 1: "Analyze Tesla stock"
Plan: 1 Research task, 1 Analysis task (depends on Research), 1 Writer task (depends on Analysis), 1 Editor task (depends on Writer).

Example 2: "Compare NVIDIA vs AMD"
Plan: 2 PARALLEL Research tasks (NVIDIA, AMD). 1 Analysis task (depends on BOTH Research tasks). 1 Writer task (depends on Analysis). 1 Editor task (depends on Writer).

Ensure your JSON output strictly adheres to the schema.
"""


def run(state: GraphState) -> dict[str, Any]:
    """
    Dynamically plan the research pipeline using an LLM.

    Args:
        state: Current GraphState. Only user_query is expected to be populated.

    Returns:
        Partial state dict updating planner_output, metadata, task_status, and execution_logs.
    """
    topic = state["user_query"]
    now = datetime.now()
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    
    llm = ChatGroq(model=model, temperature=0.1, max_retries=3)
    structured_llm = llm.with_structured_output(WorkflowPlan)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", PLANNER_PROMPT),
        ("human", "Generate a professional execution plan for the following request: '{topic}'")
    ])
    
    chain = prompt | structured_llm
    
    # ?? Execution with retries ??
    max_attempts = 3
    workflow_plan = None
    error_msg = ""
    
    start_time = time.time()
    for attempt in range(max_attempts):
        try:
            workflow_plan = chain.invoke({"topic": topic})
            break
        except Exception as e:
            error_msg = str(e)
            print(f"[planner] Attempt {attempt + 1} failed: {error_msg}")
            time.sleep(2)
            
    planning_duration = time.time() - start_time

    # ?? Handle Failure ??
    if not workflow_plan:
        return {
            "failed_node": "planner",
            "errors": [f"Planner failed to generate a valid plan after {max_attempts} attempts: {error_msg}"],
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [planner] FAILED: Planning aborted due to LLM errors."
            ]
        }

    # ?? Observability metrics ??
    parallelizable_count = sum(1 for t in workflow_plan.tasks if not t.dependencies)
    dependency_count = sum(len(t.dependencies) for t in workflow_plan.tasks)
    
    metadata: dict[str, Any] = {
        "topic": topic,
        "started_at": now.isoformat(),
        "model": model,
        "planning_duration_s": round(planning_duration, 2),
        "planning_confidence": workflow_plan.planning_confidence,
        "total_tasks_generated": len(workflow_plan.tasks),
        "parallelizable_tasks": parallelizable_count,
        "dependency_count": dependency_count,
    }

    planner_output: dict[str, Any] = {
        "topic": topic,
        "validated_at": now.isoformat(),
        "model": model,
        "plan": workflow_plan.model_dump(),
    }

    return {
        "planner_output": planner_output,
        "metadata": metadata,
        "execution_logs": [
            f"[{datetime.now().isoformat()}] [planner] "
            f"Dynamically planned {len(workflow_plan.tasks)} tasks in {planning_duration:.1f}s (Confidence: {workflow_plan.planning_confidence})"
        ],
    }
