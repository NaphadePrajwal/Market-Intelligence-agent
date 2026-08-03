"""
agents/writer.py
Executive Writer adapter - thin wrapper around _run_writer() from research_crew.py.

Design rationale:
    The writer receives two key pieces of context from upstream nodes:
      - research_results: the full raw intelligence briefing from the Researcher
      - generated_charts: whether a chart PNG was saved (from the Analyst)

    The chart_available flag controls whether the writer embeds an image
    reference in Section 3 of the report. This is the same conditional
    logic used in the original run_market_research() pipeline.

    An empty report draft is treated as a fatal error: without a draft,
    the editor has nothing to review and the pipeline cannot produce output.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from app.agents.research_crew import _build_llm, _run_writer
from app.graph.state import GraphState

_COOLDOWN_SECONDS: int = 12


def run(state: GraphState) -> dict[str, Any]:
    """
    Execute the Executive Writer (first-draft report generation).

    Transforms the researcher's raw data dump into a deeply structured,
    1,500-2,000 word executive intelligence report in strict 6-section markdown.
    Embeds the chart image reference in Section 3 when chart_available=True.

    Args:
        state: GraphState with user_query, research_results, generated_charts set.

    Returns:
        Partial state dict. On success: updates report_draft, task_status, logs.
        On failure (empty output): sets failed_node='writer', pipeline aborts.
    """
    topic = state["user_query"]
    research_results = state.get("research_results", "")
    chart_available = state.get("generated_charts", False)
    
    reflection_feedback = state.get("reflection_feedback", [])
    if reflection_feedback:
        feedback_str = "\n".join([f"- {f}" for f in reflection_feedback])
        research_results = (
            "CRITICAL REVISION FEEDBACK FROM SENIOR DIRECTOR:\n"
            f"{feedback_str}\n\n"
            "ORIGINAL RESEARCH NOTES:\n"
            f"{research_results}"
        )
        
    start = datetime.now()
    llm = _build_llm(agent_name="writer")

    try:
        report_draft = _run_writer(
            topic,
            research_results,
            llm,
        )

        if not report_draft or not report_draft.strip():
            raise ValueError(
                "Writer agent returned an empty report draft. "
                "Try a more specific topic or a different model."
            )

        elapsed = int((datetime.now() - start).total_seconds())
        word_count = len(report_draft.split())

        print(f"\n[Rate Limit Guard] Cooling down {_COOLDOWN_SECONDS}s after writer node...\n")
        time.sleep(_COOLDOWN_SECONDS)

        return {
            "report_draft": report_draft,
            "task_status": {
                **state.get("task_status", {}),
                "writer": "completed",
                "editor": "running",
            },
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [writer] "
                f"First draft complete in {elapsed}s - {word_count} words"
            ],
        }

    except Exception as exc:
        return {
            "report_draft": "",
            "failed_node":  "writer",
            "task_status": {
                **state.get("task_status", {}),
                "writer": "failed",
            },
            "errors":       [f"[writer] {str(exc)}"],
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [writer] FAILED: {str(exc)[:200]}"
            ],
        }
