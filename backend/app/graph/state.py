"""
graph/state.py
Canonical re-export of the WorkflowState model for LangGraph.

Migration note:
    The previous TypedDict GraphState has been replaced by the Pydantic
    WorkflowState model defined in app.models.workflow. The TypedDict
    approach provided no validation or serialisation. WorkflowState provides
    both via Pydantic v2.

    The GraphState alias is preserved for any third-party code or future
    migration tooling that imports it from this module.

    LangGraph 0.2.x supports Pydantic BaseModel as StateGraph state natively.
    Annotated reducers on WorkflowState fields control merge behaviour
    exactly as they did on the TypedDict.
"""

from app.models.workflow import WorkflowState

# Backward-compatible alias - prefer WorkflowState in new code.
GraphState = WorkflowState

__all__ = ["WorkflowState", "GraphState"]
