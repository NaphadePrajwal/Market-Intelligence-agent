"""
agents/analyst.py
Quantitative Analyst adapter - thin wrapper around _run_chart_generator().

Design rationale:
    Chart generation is intentionally NON-FATAL throughout this pipeline.
    If matplotlib script generation, subprocess execution, or any other step
    fails for any reason, the pipeline continues without a chart and the
    Writer node is informed via generated_charts=False.

    This mirrors the behavior of the original 5-stage pipeline exactly:
    _run_chart_generator() already returns (bool, str) and never raises.
    The analyst adapter adds a second safety net at the node level by catching
    any unexpected exception and logging it without setting failed_node.

    Why non-fatal?
    Charts enhance the report but are not required for correctness.
    A missing chart is far less disruptive than aborting a 3-minute pipeline.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from app.agents.research_crew import _build_llm
from app.graph.state import GraphState


def _run_chart_generator(research_results: str, llm) -> tuple[bool, str]:
    """Stub: chart generation not implemented - non-fatal, pipeline continues."""
    return False, "Chart generation not implemented in legacy pipeline"

_COOLDOWN_SECONDS: int = 12


def run(state: GraphState) -> dict[str, Any]:
    """
    Execute the Lead Quantitative Data Analyst (chart generator).

    Extracts numerical data from research_results, generates a matplotlib
    Python script via LLM, executes it in an isolated subprocess,
    and saves the chart to frontend/public/charts/market_trend.png.

    Args:
        state: GraphState with research_results populated.

    Returns:
        Partial state dict. Always succeeds (never sets failed_node).
        On chart success: generated_charts=True, chart_status=success_message.
        On chart failure: generated_charts=False, error appended to errors list.
    """
    research_results = state.get("research_results", "")
    start = datetime.now()
    llm = _build_llm(temperature=0.2)   # Precise code generation

    try:
        chart_ok, chart_status = _run_chart_generator(research_results, llm)

        print(f"\n[Rate Limit Guard] Cooling down {_COOLDOWN_SECONDS}s after analysis node...\n")
        time.sleep(_COOLDOWN_SECONDS)

        log_msg = (
            f"Chart saved successfully - {chart_status[:100]}"
            if chart_ok
            else f"Chart skipped (non-fatal) - {chart_status[:100]}"
        )

        result: dict[str, Any] = {
            "generated_charts":  chart_ok,
            "chart_status":      chart_status,
            "extracted_metrics": chart_status,
            "task_status": {
                **state.get("task_status", {}),
                "analysis": "completed" if chart_ok else "failed",
                "writer":   "running",
            },
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [analysis] {log_msg}"
            ],
        }

        if not chart_ok:
            result["errors"] = [f"[analysis] Chart generation skipped (non-fatal): {chart_status[:200]}"]

        return result

    except Exception as exc:
        # Double safety net - _run_chart_generator should never raise, but
        # if it does we still treat it as non-fatal and continue the pipeline.
        print(f"\n[analysis] Unexpected chart error (non-fatal): {exc}\n")
        time.sleep(_COOLDOWN_SECONDS)

        return {
            "generated_charts":  False,
            "chart_status":      f"Error (non-fatal): {str(exc)[:200]}",
            "extracted_metrics": "",
            "task_status": {
                **state.get("task_status", {}),
                "analysis": "failed",
                "writer":   "running",
            },
            "errors":           [f"[analysis] Unexpected error (non-fatal): {str(exc)[:200]}"],
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [analysis] "
                f"FAILED (non-fatal, pipeline continues): {str(exc)[:150]}"
            ],
        }
