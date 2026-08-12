"""
agents/editor.py
Senior Editor adapter - wraps _run_editor(), _run_final_revision(), _persist_report().

Design rationale:
    The editor node combines three sequential operations into one adapter:
      1. Critique    (_run_editor)          - review the first draft
      2. Revision    (_run_final_revision)  - rewrite flagged sections if needed
      3. Persistence (_persist_report)      - write the .md file to disk

    This mirrors the original run_market_research() behavior exactly.
    In the original pipeline these three calls were sequential within a single
    function; here they remain sequential within a single node.

    The conditional sleep before revision is preserved:
    - If the editor approves (returns 'APPROVED'), _run_final_revision is a
      fast-path that returns the draft unchanged - no extra LLM call needed,
      so no extra cooldown sleep is inserted.
    - If the editor requires revisions, a 12-second cooldown is inserted before
      calling _run_final_revision to avoid a TPM spike.

    The editor node is the ONLY place in the pipeline where the report is
    persisted to disk, ensuring exactly one .md file is created per run.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from app.agents.research_crew import (
    _build_llm,
    _persist_report,
)
from app.llm.router import router

from app.graph.state import GraphState


def _run_editor(topic: str, research_results: str, report_draft: str, llm) -> str:
    """Stub: always approve the draft (real implementation would call LLM)."""
    return "APPROVED"


def _run_final_revision(
    topic: str,
    research_results: str,
    report_draft: str,
    editor_critique: str,
    llm,
) -> str:
    """Stub: return draft unchanged (real implementation would call LLM for revisions)."""
    return report_draft

_COOLDOWN_SECONDS: int = 60


def run(state: GraphState) -> dict[str, Any]:
    """
    Execute the Senior Editor: critique -> optional revision -> persist to disk.

    Args:
        state: GraphState with user_query, research_results, report_draft set.

    Returns:
        Partial state dict. On success: updates editor_critique, final_report,
        saved_path, metadata, task_status, execution_logs.
        On failure: sets failed_node='editor', pipeline routes to END.
    """
    topic = state["user_query"]
    research_results = state.get("research_results", "")
    report_draft = state.get("report_draft", "")
    start = datetime.now()

    # Editor uses a colder temperature for zero-tolerance critiquing.
    # Writer uses a warmer temperature for the final revision pass.
    editor_llm = _build_llm(agent_name="editor")
    writer_llm = _build_llm(agent_name="writer")

    try:
        # ?? Step 1: Critique ???????????????????????????????????????????????????
        critique = _run_editor(topic, research_results, report_draft, editor_llm)
        approved = critique.strip().upper() == "APPROVED"

        print(f"\nEditor verdict: {'APPROVED' if approved else 'REVISIONS REQUIRED'}\n")

        if not approved:
            print(f"Critique preview: {critique[:300]}...\n")

        # ?? Step 2: Conditional revision cooldown ??????????????????????????????
        # Only sleep if a revision LLM call is actually needed.
        # Approved drafts use a fast-path in _run_final_revision (no LLM call).
        if not approved:
            print(f"\n[Rate Limit Guard] Cooling down {_COOLDOWN_SECONDS}s before final revision...\n")
            time.sleep(_COOLDOWN_SECONDS)

        # ?? Step 3: Final revision (or fast-path approval) ?????????????????????
        final_report = _run_final_revision(
            topic, research_results, report_draft, critique, writer_llm
        )

        if not final_report or not final_report.strip():
            raise ValueError("Final report is empty after revision pass.")

        # ?? Step 4: Persist to disk ????????????????????????????????????????????
        saved_path = _persist_report(topic, final_report)

        elapsed = int((datetime.now() - start).total_seconds())
        word_count = len(final_report.split())

        updated_metadata: dict[str, Any] = {
            **state.get("metadata", {}),
            "completed_at":      datetime.now().isoformat(),
            "editor_approved":   approved,
            "word_count":        word_count,
            "elapsed_editor_s":  elapsed,
        }

        return {
            "editor_critique": critique,
            "final_report":    final_report,
            "saved_path":      str(saved_path),
            "metadata":        updated_metadata,
            "task_status": {
                **state.get("task_status", {}),
                "editor": "completed",
            },
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [editor] "
                f"Verdict: {'APPROVED' if approved else 'REVISED'} - "
                f"{word_count} words - saved: {saved_path.name}"
            ],
            "llm_routing_metadata": [router.get_active_config("editor")],
        }

    except Exception as exc:
        return {
            "final_report": "",
            "saved_path":   "",
            "failed_node":  "editor",
            "task_status": {
                **state.get("task_status", {}),
                "editor": "failed",
            },
            "errors": [f"Editor failed: {str(exc)[:200]}"],
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [editor] FAILED: {str(exc)[:100]}"
            ],
            "llm_routing_metadata": [router.get_active_config("editor")],
        }
