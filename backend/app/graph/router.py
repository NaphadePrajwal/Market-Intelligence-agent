"""
graph/router.py
Conditional edge functions for the LangGraph StateGraph.

Design rationale:
    Routing logic is isolated from node business logic in this dedicated module.
    Each router function inspects WorkflowState and returns a string key that
    LangGraph uses to select the next node or route to END.

    This separation means routing policy can be changed (e.g., adding a retry
    loop or a human-approval branch) without touching any node implementation.

Migration note (TypedDict -> Pydantic):
    The previous implementation used state.get("failed_node") which is a
    dict method. WorkflowState is a Pydantic BaseModel - attribute access
    (state.failed_node) is used instead.
"""

from __future__ import annotations

from typing import Literal

from app.models.workflow import WorkflowState


def route_after_node(state: WorkflowState) -> Literal["continue", "end"]:
    """
    Standard conditional edge used after every node except the terminal editor node.

    Returns 'end' if a fatal node failure was recorded (failed_node is set),
    otherwise returns 'continue' to advance to the next node in the pipeline.

    Non-fatal failures (e.g., chart generation errors in the analysis node)
    do NOT set failed_node - they are captured in the errors list and the
    pipeline continues normally with generated_charts=False.

    Args:
        state: Current WorkflowState after a node has executed.

    Returns:
        'continue' -> advance to the next pipeline node
        'end'      -> route to END (abort pipeline, surface error to FastAPI)
    """
    if state.failed_node:
        return "end"
    return "continue"

