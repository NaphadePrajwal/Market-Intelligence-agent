"""
agents/researcher.py
Researcher agent adapter - thin wrapper around _run_researcher() from research_crew.py.

Design rationale:
    All LLM prompt engineering, tool binding (web_search + web_scraper),
    AgentExecutor configuration, and _invoke_with_retry logic lives in
    research_crew.py - it is not duplicated here.

    This module's only responsibility is to:
      1. Extract what it needs from GraphState
      2. Build the appropriately-temperatured LLM instance
      3. Delegate to the proven _run_researcher() implementation
      4. Apply the inter-stage rate-limit cooldown
      5. Package the result as a partial GraphState dict

    This separation means the researcher's LLM logic can be upgraded
    independently of the graph wiring.

Rate-limit note:
    Groq's free tier enforces a 12,000 TPM (tokens per minute) limit.
    A 12-second sleep after each node call lets the TPM counter roll over
    before the next LLM call fires, preventing cascading 429 errors.
    This mirrors the original run_market_research() behavior exactly.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from app.agents.research_crew import _build_llm, _run_researcher
from app.graph.state import GraphState

# Inter-stage cooldown (seconds) - Groq TPM rate-limit protection.
_COOLDOWN_SECONDS: int = 60


def run(state: GraphState) -> dict[str, Any]:
    """
    Execute the Lead Researcher agent on the user's topic.

    Runs 5+ web searches, scrapes 4+ pages, and returns an 800+ word
    raw intelligence briefing with source URLs and direct quotes.

    Args:
        state: GraphState with user_query populated.

    Returns:
        Partial state dict. On success: updates research_results, task_status,
        execution_logs. On failure: sets failed_node, appends to errors -
        the router will short-circuit the pipeline to END.
    """
    topic = state["user_query"]
    start = datetime.now()
    llm = _build_llm(agent_name="researcher")

    try:
        research_results = _run_researcher(
            topic=topic,
            llm=llm,
            hybrid_context=state.get("hybrid_context", "")
        )

        if not research_results or not research_results.strip():
            raise RuntimeError(
                "Lead Researcher returned empty output. "
                "DuckDuckGo may be rate-limiting - wait 60s and retry, "
                "or try a more specific topic."
            )

        elapsed = int((datetime.now() - start).total_seconds())
        word_count = len(research_results.split())

        print(f"\n[Rate Limit Guard] Cooling down {_COOLDOWN_SECONDS}s after research node...\n")
        time.sleep(_COOLDOWN_SECONDS)

        return {
            "research_results": research_results,
            "task_status": {
                **state.get("task_status", {}),
                "research": "completed",
                "analysis": "running",
            },
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [research] "
                f"Completed in {elapsed}s - {word_count} words collected"
            ],
        }

    except Exception as exc:
        return {
            "research_results": "",
            "failed_node":      "research",
            "task_status": {
                **state.get("task_status", {}),
                "research": "failed",
            },
            "errors":           [f"[research] {str(exc)}"],
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [research] FAILED: {str(exc)[:200]}"
            ],
        }
