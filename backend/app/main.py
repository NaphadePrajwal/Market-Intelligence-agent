"""
main.py
FastAPI application layer - exposes the multi-agent research engine via HTTP.

Internally uses the LangGraph StateGraph pipeline (app.graph.graph).
Externally, all API contracts are identical to the previous implementation
with one additive change: POST /api/research now returns workflow_id.

Endpoints (existing):
  GET  /api/health                        -> liveness probe
  POST /api/research                      -> run the agent graph, return the markdown report
  GET  /api/reports                       -> list all reports saved to disk
  GET  /api/reports/{filename}            -> fetch a specific saved report

Endpoints (new - workflow observability):
  GET  /api/workflow/{workflow_id}                 -> WorkflowSummary
  GET  /api/workflow/{workflow_id}/tasks           -> list of TaskResponse
  GET  /api/workflow/{workflow_id}/tasks/{task_id} -> single TaskResponse
  GET  /api/workflow/{workflow_id}/stats           -> ExecutionStats
  GET  /api/workflow/{workflow_id}/logs            -> execution log lines
"""

import sys
import io
import os
from dotenv import load_dotenv

# Force reload from .env in case terminal cached older models
load_dotenv(override=True)
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional
from datetime import datetime
from pathlib import Path

# -- Windows UTF-8 fix --
# Must happen BEFORE any LangChain/Groq imports so every thread inherits UTF-8.
# Prevents 'charmap' codec errors when LLM output or tool results contain emojis.
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"

def _reconfigure_streams() -> None:
    """Reconfigure stdout/stderr to UTF-8 with replacement on errors.
    
    Called once in the main thread and once in every worker thread spawned by
    the ThreadPoolExecutor, because reconfigure() is per-stream-object and the
    worker threads share the same sys.stdout reference but the Windows console
    may override encoding per-thread on some Python/uvicorn combinations.
    """
    if sys.platform == "win32":
        for _stream in (sys.stdout, sys.stderr):
            if _stream is None:
                continue
            if hasattr(_stream, "reconfigure"):
                try:
                    _stream.reconfigure(encoding="utf-8", errors="replace")
                except Exception:
                    pass
            elif hasattr(_stream, "buffer"):
                wrapped = io.TextIOWrapper(
                    _stream.buffer, encoding="utf-8", errors="replace"
                )
                if _stream is sys.stdout:
                    sys.stdout = wrapped
                else:
                    sys.stderr = wrapped

_reconfigure_streams()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Always resolve .env relative to this file so it loads correctly
# regardless of the directory uvicorn is launched from.
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=_ENV_FILE, override=True)

# Import the Dynamic Execution Engine runner
# The execution runner functions are imported inside the run_research endpoint

# -- Thread pool for running blocking crew work off the async event loop --
# Using a single-worker pool so only one research job runs at a time (Groq
# rate-limits are per-key; parallel jobs would hit 429 errors).
# The initializer reconfigures stdout/stderr in every worker thread before
# any research code runs, preventing 'charmap' codec crashes on Windows.
_executor = ThreadPoolExecutor(max_workers=1, initializer=_reconfigure_streams)

# ?? App setup ?????????????????????????????????????????????????????????????????

app = FastAPI(
    title="Market Intelligence Agent API",
    description=(
        "Autonomous multi-agent market research system powered by LangChain + Groq. "
        "Submit any topic and receive a full executive intelligence report."
    ),
    version="1.0.0",
)

@app.on_event("startup")
async def startup_event():
    from app.services.scheduler_service import start_scheduler
    start_scheduler()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

# Placeholder value written by the template - treat as unconfigured
_PLACEHOLDER_KEY = "your_groq_api_key_here"


def _is_key_configured() -> bool:
    key = os.getenv("GROQ_API_KEY", "")
    return bool(key) and key != _PLACEHOLDER_KEY


# ?? Pydantic schemas ??????????????????????????????????????????????????????????

class ResearchRequest(BaseModel):
    topic: str = Field(
        ...,
        min_length=0,
        max_length=100000,
        description="The market, industry trend, or research topic to analyse.",
        examples=["Global EV Battery Market 2025"],
    )

class ResearchResponse(BaseModel):
    workflow_id: str
    workflow_status: str
    created_at: str
    current_stage: str
    estimated_progress: float
    final_report: Optional[str] = None
    execution_summary: dict[str, Any]
    execution_metrics: dict[str, Any]


# ?? Endpoints ?????????????????????????????????????????????????????????????????

from app.api.endpoints import memory, documents, rag, llm, reviews
from app.api import analytics, scheduler, export
app.include_router(memory.router, prefix="/api/memory", tags=["Memory"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents"])
app.include_router(analytics.router)
app.include_router(scheduler.router)
app.include_router(scheduler.template_router)
app.include_router(rag.router, prefix="/api/rag", tags=["RAG"])
app.include_router(llm.router, prefix="/api/llm", tags=["LLM Routing"])
app.include_router(reviews.router, prefix="/api/reviews", tags=["HITL Reviews"])
app.include_router(export.router, prefix="/api/export", tags=["Export Engine"])

@app.get("/api/health", tags=["System"])
async def health_check():
    """Liveness probe - confirms the backend is up and API key is configured."""
    key_ok = _is_key_configured()
    return {
        "status": "ok" if key_ok else "degraded",
        "timestamp": datetime.now().isoformat(),
        "groq_key_configured": key_ok,
        "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
    }


@app.post("/api/research", tags=["Research"], response_model=ResearchResponse)
async def run_research(request: ResearchRequest):
    """
    Deploy the Dynamic LangGraph research pipeline for the given topic.

    This endpoint is non-blocking. It initializes the workflow state and submits the
    research job to a background thread. It immediately returns the workflow_id.
    
    API callers should use GET /api/workflow/{workflow_id} to stream real-time progress.
    """
    if not _is_key_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "GROQ_API_KEY is not configured or is still set to the placeholder value. "
                "Edit backend/.env, replace 'your_groq_api_key_here' with your real key, "
                "and restart the server. Get a free key at https://console.groq.com"
            ),
        )

    from app.execution.workflow_runner import (
        start_dynamic_research_graph,
        _run_graph_streaming,
        get_dynamic_workflow
    )
    from app.services.workflow_service import get_summary, get_statistics

    try:
        # Initialize workflow and get ID (synchronous, very fast)
        workflow_id = start_dynamic_research_graph(topic=request.topic)
        
        # Submit the streaming graph execution to the background thread pool
        _executor.submit(_run_graph_streaming, workflow_id)

        # Retrieve the initial state to construct the immediate response
        state = get_dynamic_workflow(workflow_id)
        if not state:
            raise HTTPException(status_code=500, detail="Failed to initialize workflow state.")

        summary = get_summary(state)
        metrics = get_statistics(state)

        return ResearchResponse(
            workflow_id=workflow_id,
            workflow_status=state.workflow_status.value,
            created_at=state.created_at.isoformat(),
            current_stage=state.workflow_status.value,
            estimated_progress=0.0,
            final_report=None,
            execution_summary=summary,
            execution_metrics=metrics,
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Research crew encountered an error: {str(e)}",
        )


@app.get("/api/reports", tags=["Reports"])
async def list_reports():
    """Return metadata for all previously saved markdown reports."""
    files = sorted(REPORTS_DIR.glob("*.md"), reverse=True)
    reports = []
    for f in files:
        if f.name == "README.md":
            continue
        stat = f.stat()
        reports.append({
            "filename":     f.name,
            "topic_slug":   "_".join(f.stem.split("_")[2:]),
            "created_at":   datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "size_bytes":   stat.st_size,
        })
    return {"reports": reports, "count": len(reports)}


@app.get("/api/reports/{filename}", tags=["Reports"])
async def get_report(filename: str):
    """Fetch the markdown content of a previously saved report by filename."""
    filepath = REPORTS_DIR / filename
    if not filepath.exists() or filepath.suffix != ".md":
        raise HTTPException(status_code=404, detail=f"Report '{filename}' not found.")
    return {"filename": filename, "report": filepath.read_text(encoding="utf-8")}


# ?? Workflow observability endpoints ??????????????????????????????????????????
# These endpoints expose the WorkflowState stored in the in-memory registry
# after each graph.invoke() completes. They require a workflow_id returned
# by POST /api/research in the "workflow_id" field of the JSON response.

def _get_workflow_or_404(workflow_id: str):
    """Helper: fetch a WorkflowState from the registry or raise 404."""
    from app.execution.workflow_runner import get_dynamic_workflow
    state = get_dynamic_workflow(workflow_id)
    if state is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Workflow '{workflow_id}' not found. "
                "It may have expired from the in-memory registry (server restart) "
                "or the workflow_id is incorrect."
            ),
        )
    return state


@app.get("/api/workflow/{workflow_id}", tags=["Workflow"])
async def get_workflow_summary(workflow_id: str):
    """
    Return a lightweight summary of a completed workflow.

    Includes overall status, task counts, per-task summaries,
    total duration, and any errors.

    Args:
        workflow_id: UUID returned by POST /api/research in the workflow_id field.
    """
    from app.services.workflow_service import get_summary
    state = _get_workflow_or_404(workflow_id)
    return get_summary(state)


@app.get("/api/workflow/{workflow_id}/tasks", tags=["Workflow"])
async def list_workflow_tasks(workflow_id: str):
    """
    Return the full TaskResponse detail for every task in the workflow.

    Includes execution metadata, structured logs, output data, and
    error information for each of the five pipeline tasks.

    Args:
        workflow_id: UUID returned by POST /api/research.
    """
    from app.schemas.task_schema import TaskResponse
    from app.services.workflow_service import get_all_tasks
    state = _get_workflow_or_404(workflow_id)
    tasks = get_all_tasks(state)
    return {
        "workflow_id": workflow_id,
        "tasks": [TaskResponse.from_task(t).model_dump() for t in tasks],
        "count":  len(tasks),
    }


@app.get("/api/workflow/{workflow_id}/tasks/{task_id}", tags=["Workflow"])
async def get_workflow_task(workflow_id: str, task_id: str):
    """
    Return the full TaskResponse for a specific task by its ID.

    Standard task IDs: planner_task, research_task, analysis_task,
    writer_task, editor_task.

    Args:
        workflow_id: UUID returned by POST /api/research.
        task_id:     Deterministic task ID (see above).
    """
    from app.schemas.task_schema import TaskResponse
    from app.services.workflow_service import get_task
    state = _get_workflow_or_404(workflow_id)
    task = get_task(state, task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"Task '{task_id}' not found in workflow '{workflow_id}'."
        )
    return TaskResponse.from_task(task).model_dump()


@app.get("/api/workflow/{workflow_id}/metrics", tags=["Workflow"])
async def get_workflow_metrics(workflow_id: str):
    """
    Return detailed execution statistics for a completed workflow.

    Includes per-agent breakdowns (duration, tokens, status),
    total token usage, chart/editor quality metrics, and word count.

    Args:
        workflow_id: UUID returned by POST /api/research.
    """
    from app.services.workflow_service import get_statistics
    state = _get_workflow_or_404(workflow_id)
    return get_statistics(state)


@app.get("/api/workflow/{workflow_id}/logs", tags=["Workflow"])
async def get_workflow_logs(workflow_id: str):
    """
    Return all execution logs and high-level history for a workflow.

    execution_logs:    Detailed timestamped lines from every node.
    execution_history: High-level event records (START/COMPLETE/FAIL per task).

    Args:
        workflow_id: UUID returned by POST /api/research.
    """
    state = _get_workflow_or_404(workflow_id)
    return {
        "workflow_id":       workflow_id,
        "execution_logs":    state.execution_logs,
        "execution_history": state.execution_history,
        "total_log_entries": len(state.execution_logs),
    }

