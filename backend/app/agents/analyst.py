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

import os
import re
import subprocess
import tempfile
import time
from datetime import datetime
from typing import Any

from app.agents.research_crew import _build_llm
from app.graph.state import GraphState


def _run_chart_generator(research_results: str, llm) -> tuple[bool, str]:
    """Generates a matplotlib python script via LLM and executes it."""
    prompt = f"""
    You are an expert Data Analyst and Python programmer.
    Analyze the following research results and extract any numerical trends or data points.
    Write a Python script using `matplotlib` to visualize this data in a professional, clean chart.
    
    Requirements:
    1. The script MUST save the output chart exactly to this absolute path:
       `d:/market_intelligence_agent/frontend/public/charts/market_trend.png`
    2. Ensure the directory exists before saving (create it if not).
    3. Do NOT use plt.show(), only plt.savefig().
    4. Provide ONLY the Python code in a single markdown block (```python ... ```). Do not include any explanations.
    
    Research Results:
    {research_results}
    """
    
    try:
        response = llm.invoke(prompt)
        content = getattr(response, "content", str(response))
        
        # Extract python code
        match = re.search(r"```(?:python)?\n(.*?)```", content, re.DOTALL)
        if not match:
            return False, "Failed to parse Python code from LLM response."
            
        code = match.group(1).strip()
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_path = f.name
            
        try:
            result = subprocess.run(
                ["python", temp_path],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0:
                return True, "Chart generated and saved successfully."
            else:
                return False, f"Chart script failed: {result.stderr[:200]}"
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    except Exception as e:
        return False, f"Error generating chart: {str(e)[:200]}"

_COOLDOWN_SECONDS: int = 60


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
    llm = _build_llm(agent_name="analyst")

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
