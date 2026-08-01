"""
execution/__init__.py
Public API for the Dynamic Execution Engine package.

Exports the minimal surface area needed by external callers:
- FastAPI main.py: run_dynamic_research_graph, get_dynamic_workflow, get_engine
- Tests: build_engine, AgentRegistry, AgentAdapter, Scheduler, TaskExecutor

Internal modules (execution_engine, executor, etc.) can be imported directly
when needed - this __init__ just exposes the most commonly used symbols.
"""

from app.execution.agent_registry import (
    AgentAdapter,
    AgentNotFoundError,
    AgentAlreadyRegisteredError,
    AgentRegistry,
    get_registry,
)
from app.execution.scheduler import (
    Scheduler,
    get_scheduler,
)
from app.execution.executor import (
    ExecutionError,
    TaskExecutionResult,
    TaskExecutor,
    get_executor,
)
from app.execution.execution_metrics import (
    MetricsCollector,
    TaskMetrics,
    TaskTimer,
    WorkflowMetrics,
)
from app.execution.execution_engine import (
    ExecutionEngine,
    get_engine,
)
from app.execution.workflow_runner import (
    build_engine,
    dynamic_research_graph,
    get_dynamic_workflow,
    start_dynamic_research_graph,
    _run_graph_streaming,
)

__all__ = [
    # Registry
    "AgentAdapter",
    "AgentNotFoundError",
    "AgentAlreadyRegisteredError",
    "AgentRegistry",
    "get_registry",
    # Scheduler
    "Scheduler",
    "get_scheduler",
    # Executor
    "ExecutionError",
    "TaskExecutionResult",
    "TaskExecutor",
    "get_executor",
    # Metrics
    "MetricsCollector",
    "TaskMetrics",
    "TaskTimer",
    "WorkflowMetrics",
    # Engine
    "ExecutionEngine",
    "get_engine",
    # Runner
    "build_engine",
    "dynamic_research_graph",
    "get_dynamic_workflow",
    "start_dynamic_research_graph",
    "_run_graph_streaming",
]
