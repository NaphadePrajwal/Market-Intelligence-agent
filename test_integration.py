"""
Integration test for the execution engine with mock agents.
Tests non-fatal failure propagation and full pipeline execution.
"""
import sys
sys.path.insert(0, 'backend')

from app.models.enums import AgentType, WorkflowStatus, TaskStatus
from app.models.task import Task
from app.models.workflow import WorkflowState, _merge_dicts
from app.services.workflow_service import (
    create_workflow, create_pipeline_tasks, start_task, complete_task
)
from app.execution.scheduler import Scheduler
from app.execution.agent_registry import AgentAdapter, AgentRegistry
from app.execution.executor import TaskExecutor
from app.execution.execution_metrics import MetricsCollector
from app.execution.execution_engine import ExecutionEngine


# Mock agent functions
def mock_research(ctx):
    return {
        'research_results': 'Tesla market data: Q1 revenue $25B, stock up 15%.',
        'execution_logs': ['[2026-01-01T00:00:00] [research] Done in 5s - 100 words']
    }

def mock_analysis_fail(ctx):
    # Non-fatal failure path - note: does NOT set failed_node
    return {
        'generated_charts': False,
        'chart_status': 'Chart generation not implemented (non-fatal)',
        'extracted_metrics': '',
        'execution_logs': ['[2026-01-01T00:00:00] [analysis] Chart skipped (non-fatal)'],
        'errors': ['[analysis] Chart skipped (non-fatal): stub']
    }

def mock_writer(ctx):
    assert ctx['research_results'], "Writer needs research_results"
    return {
        'report_draft': '# Tesla Report\n\n## Executive Summary\n\nTesla generated $25B in Q1 revenue.',
        'execution_logs': ['[2026-01-01T00:00:00] [writer] Draft complete: 100 words']
    }

def mock_editor(ctx):
    assert ctx['report_draft'], "Editor needs report_draft"
    return {
        'editor_critique': 'APPROVED',
        'final_report': ctx['report_draft'] + '\n\n---\n*Final version approved.*',
        'saved_path': 'backend/reports/test_report.md',
        'metadata': {'editor_approved': True, 'word_count': 120},
        'execution_logs': ['[2026-01-01T00:00:00] [editor] APPROVED - 120 words']
    }


# Context builders
def r_ctx(task, state): return {'user_query': state.user_query, 'research_results': '', 'generated_charts': False, 'task_status': {}}
def a_ctx(task, state): return {'user_query': state.user_query, 'research_results': state.research_results, 'generated_charts': False, 'task_status': {}}
def w_ctx(task, state): return {'user_query': state.user_query, 'research_results': state.research_results, 'generated_charts': state.generated_charts, 'task_status': {}}
def e_ctx(task, state): return {'user_query': state.user_query, 'research_results': state.research_results, 'report_draft': state.report_draft, 'task_status': {}}


# Build test registry
registry = AgentRegistry()
registry.register(AgentType.RESEARCH, AgentAdapter(AgentType.RESEARCH, mock_research, r_ctx, ['research_results'], True, 'mock research'))
registry.register(AgentType.ANALYSIS, AgentAdapter(AgentType.ANALYSIS, mock_analysis_fail, a_ctx, ['generated_charts', 'chart_status', 'extracted_metrics'], False, 'mock analysis'))
registry.register(AgentType.WRITER,   AgentAdapter(AgentType.WRITER,   mock_writer,       w_ctx, ['report_draft'], True, 'mock writer'))
registry.register(AgentType.EDITOR,   AgentAdapter(AgentType.EDITOR,   mock_editor,       e_ctx, ['editor_critique', 'final_report', 'saved_path', 'metadata'], True, 'mock editor'))


# Build engine
scheduler = Scheduler()
mc = MetricsCollector()
executor = TaskExecutor(mc)
engine = ExecutionEngine(scheduler, registry, executor, mc)

# Create initial state
state = create_workflow('Tesla Analysis')
tasks = create_pipeline_tasks('Tesla Analysis')
state = state.model_copy(update={'tasks': tasks})

# Simulate planner node completing planner_task
su = start_task(state, 'planner_task')
state = state.model_copy(update={'tasks': {**state.tasks, **su.get('tasks', {})}})
cu = complete_task(state, 'planner_task', {'topic': 'Tesla Analysis'}, 1.0)
state = state.model_copy(update={
    'tasks': {**state.tasks, **cu.get('tasks', {})},
    'completed_task_ids': ['planner_task'],
})


def apply_update(state, update):
    """Simulate LangGraph reducer merging."""
    new_tasks = _merge_dicts(state.tasks, update.get('tasks', {}))
    new_errors = state.errors + update.get('errors', [])
    new_logs = state.execution_logs + update.get('execution_logs', [])
    new_history = state.execution_history + update.get('execution_history', [])
    
    scalar_overrides = {}
    for key in ['research_results', 'generated_charts', 'report_draft', 
                'editor_critique', 'final_report', 'saved_path',
                'workflow_status', 'failed_node', 'current_task_id',
                'running_task_ids', 'completed_task_ids', 'failed_task_ids', 'completed_at']:
        if key in update:
            scalar_overrides[key] = update[key]
    
    new_meta = _merge_dicts(state.metadata, update.get('metadata', {}))
    
    return state.model_copy(update={
        'tasks': new_tasks,
        'errors': new_errors,
        'execution_logs': new_logs,
        'execution_history': new_history,
        'metadata': new_meta,
        **scalar_overrides,
    })


print("=== Integration Test: Full Pipeline Execution (with non-fatal analysis failure) ===\n")

max_steps = 10
step = 0
while step < max_steps:
    step += 1
    print(f"Step {step}:")
    update = engine.run_next_task(state)
    state = apply_update(state, update)
    
    print(f"  completed: {state.completed_task_ids}")
    print(f"  failed_task_ids: {state.failed_task_ids}")
    print(f"  failed_node: {state.failed_node}")
    print(f"  workflow_status: {state.workflow_status}")
    
    if state.failed_node:
        print(f"\n[FATAL FAILURE] Pipeline aborted at: {state.failed_node}")
        sys.exit(1)
    
    if engine.is_complete(state):
        print(f"\n[COMPLETE] Workflow finished!")
        break
else:
    print("\n[ERROR] Max steps reached - possible infinite loop!")
    sys.exit(1)

print()
print("=== Final Results ===")
print(f"Workflow status: {state.workflow_status}")
print(f"Errors (non-fatal): {state.errors}")
print(f"Final report (first 120 chars): {repr(state.final_report[:120]) if state.final_report else '[MISSING]'}")
print(f"Saved path: {state.saved_path}")
print()

# Assertions
assert state.final_report, "final_report must not be empty"
assert not state.failed_node, "failed_node must be None (no fatal failures)"
# analysis_task completes successfully even with chart failure
# (non-fatal: agent doesn't set failed_node, executor treats it as success)
assert 'analysis_task' in state.completed_task_ids, "analysis_task should be COMPLETED (non-fatal path)"
assert 'research_task' in state.completed_task_ids, "research_task should be COMPLETED"
assert 'writer_task' in state.completed_task_ids, "writer_task should be COMPLETED"
assert 'editor_task' in state.completed_task_ids, "editor_task should be COMPLETED"
# All 5 tasks including planner should have completed
assert len(state.completed_task_ids) == 5, f"Expected 5 completed tasks, got {len(state.completed_task_ids)}"

print("[ALL ASSERTIONS PASSED]")
print("[TEST PASSED] Full pipeline ran to completion with non-fatal analysis gracefully handled!")
