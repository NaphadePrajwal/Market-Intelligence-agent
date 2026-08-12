"""
agents/reflection.py
Autonomous Quality Evaluator agent.

Design rationale:
    The reflection agent intercepts the writer's report draft before it reaches the editor.
    It evaluates the draft against rigorous standards.
    If it scores >= 90 (PASS), it completes and the downstream editor runs.
    If it scores < 90 (FAIL), it triggers a rewrite by spawning a NEW writer task
    and a NEW reflection task dynamically, up to a maximum of 3 cycles.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from typing import Any
import uuid

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from app.models.enums import AgentType, Priority, TaskStatus
from app.models.task import ExecutionMetadata, Task
from app.graph.state import GraphState


class ReflectionOutput(BaseModel):
    overall_score: int = Field(description="Score out of 100 based on rigorous quality standards.")
    decision: str = Field(description="Either 'PASS' (>= 90) or 'REWRITE' (< 90).")
    feedback_notes: list[str] = Field(description="Specific, actionable feedback points for improvement.")


REFLECTION_PROMPT = """You are a Principal Strategy Consultant and Senior Research Director.
Your job is to rigorously evaluate a drafted market intelligence report.

Your standards are exceptionally high. A report must be:
1. Deeply analytical and insightful (not just a summary of facts).
2. Well-structured, strictly adhering to professional markdown formatting.
3. Free of fluff, jargon, or generic statements.
4. Highly actionable for executive decision-makers.

If the report meets these standards (Score >= 90), output "decision": "PASS".
If it falls short, output "decision": "REWRITE", and provide exactly ONE very short sentence in "feedback_notes" on what to fix. (Keep it under 15 words to avoid tool generation limits).

Focus on structural improvements, depth of insight, and clarity.
"""

from app.llm.router import router

def run(state: Any) -> dict[str, Any]:
    """
    Execute the Reflection Agent.
    Note: state here is the adapter dictionary built by workflow_runner.py.
    """
    topic = state.get("user_query", "")
    report_draft = state.get("report_draft", "")
    cycles = state.get("reflection_cycles", 0)
    current_task_id = state.get("current_task_id", "")
    all_tasks = state.get("all_tasks", {})
    
    start = datetime.now()
    llm = router.get_model("reflection")
    structured_llm = llm.with_structured_output(ReflectionOutput)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", REFLECTION_PROMPT),
        ("human", "Topic: {topic}\n\nDraft Report:\n{report_draft}\n\nEvaluate the report.")
    ])
    
    chain = prompt | structured_llm
    
    try:
        result: ReflectionOutput = chain.invoke({
            "topic": topic,
            "report_draft": report_draft,
        })
        
        elapsed = int((datetime.now() - start).total_seconds())
        
        score = result.overall_score
        decision = result.decision
        feedback = result.feedback_notes
        
        history_entry = {
            "cycle": cycles + 1,
            "score": score,
            "decision": decision,
            "feedback": feedback,
            "evaluated_at": datetime.now().isoformat()
        }
        
        log_msg = f"[{datetime.now().isoformat()}] [reflection] Evaluated in {elapsed}s. Score: {score}. Decision: {decision}."
        
        if score >= 90 or cycles >= 2: # Max 3 cycles (0, 1, 2)
            # PASS (or max cycles reached)
            return {
                "reflection_score": score,
                "quality_status": "PASS" if score >= 90 else "PASS (MAX CYCLES)",
                "reflection_cycles": cycles + 1,
                "reflection_history": [history_entry],
                "execution_logs": [log_msg, f"[{datetime.now().isoformat()}] [reflection] Draft approved for Editor."],
                "task_status": {**state.get("task_status", {}), "reflection": "completed"},
                "llm_routing_metadata": [router.get_active_config("reflection")],
            }
        
        # FAIL - trigger rewrite
        # Create new tasks
        writer_id = f"writer_rev_{cycles + 1}_{uuid.uuid4().hex[:6]}"
        reflection_id = f"reflection_rev_{cycles + 1}_{uuid.uuid4().hex[:6]}"
        
        new_tasks = {}
        
        new_tasks[writer_id] = Task(
            id=writer_id,
            title=f"Executive Writer (Revision {cycles + 1})",
            description="Revise the report draft based on rigorous reflection feedback.",
            agent=AgentType.WRITER,
            priority=Priority.HIGH,
            depends_on=[], # Instantly ready!
            execution_metadata=ExecutionMetadata(estimated_duration_s=60.0),
            tags=["revision", "writer"],
            metadata={"workflow_position": "revision_writer"}
        ).model_dump()
        
        new_tasks[reflection_id] = Task(
            id=reflection_id,
            title=f"Autonomous Quality Reflection (Revision {cycles + 1})",
            description="Evaluate the revised report draft.",
            agent=AgentType.REFLECTION,
            priority=Priority.HIGH,
            depends_on=[writer_id],
            execution_metadata=ExecutionMetadata(estimated_duration_s=30.0),
            tags=["quality", "reflection", "revision"],
            metadata={"workflow_position": "quality_gate"}
        ).model_dump()
        
        # Find downstream tasks waiting on CURRENT reflection task
        for tid, t_raw in all_tasks.items():
            status_val = getattr(t_raw.get("status"), "value", t_raw.get("status"))
            if status_val in ["planned", "ready", "PLANNED", "READY"]:
                deps = t_raw.get("depends_on", [])
                if current_task_id in deps:
                    # Update dependency
                    updated_task = Task(**t_raw)
                    updated_task.depends_on = [dep if dep != current_task_id else reflection_id for dep in deps]
                    new_tasks[tid] = updated_task.model_dump()
        
        return {
            "reflection_score": score,
            "quality_status": "REWRITE",
            "reflection_cycles": cycles + 1,
            "writer_revisions": cycles + 1,
            "reflection_feedback": feedback, # appending
            "improvement_log": [f"Cycle {cycles + 1}: Required fixes for {len(feedback)} issues."],
            "reflection_history": [history_entry],
            "execution_logs": [log_msg, f"[{datetime.now().isoformat()}] [reflection] Spawning revision tasks."],
            "tasks": new_tasks,
            "task_status": {**state.get("task_status", {}), "reflection": "completed"},
            "llm_routing_metadata": [router.get_active_config("reflection")],
        }
        
    except Exception as exc:
        # Fallback to REWRITE on LLM parse errors to avoid fatal pipeline crashes
        score = 50
        decision = "REWRITE"
        feedback = [f"Automated fallback due to evaluator LLM error. Please review the draft carefully and improve depth."]
        
        history_entry = {
            "cycle": cycles + 1,
            "score": score,
            "decision": decision,
            "feedback": feedback,
            "evaluated_at": datetime.now().isoformat()
        }
        
        log_msg = f"[{datetime.now().isoformat()}] [reflection] LLM parsing failed. Falling back to REWRITE."
        
        # Create new tasks
        writer_id = f"writer_rev_{cycles + 1}_{uuid.uuid4().hex[:6]}"
        reflection_id = f"reflection_rev_{cycles + 1}_{uuid.uuid4().hex[:6]}"
        
        new_tasks = {}
        
        new_tasks[writer_id] = Task(
            id=writer_id,
            title=f"Executive Writer (Revision {cycles + 1})",
            description="Revise the report draft based on rigorous reflection feedback.",
            agent=AgentType.WRITER,
            priority=Priority.HIGH,
            depends_on=[],
            execution_metadata=ExecutionMetadata(estimated_duration_s=60.0),
            tags=["revision", "writer"],
            metadata={"workflow_position": "revision_writer"}
        ).model_dump()
        
        new_tasks[reflection_id] = Task(
            id=reflection_id,
            title=f"Autonomous Quality Reflection (Revision {cycles + 1})",
            description="Evaluate the revised report draft.",
            agent=AgentType.REFLECTION,
            priority=Priority.HIGH,
            depends_on=[writer_id],
            execution_metadata=ExecutionMetadata(estimated_duration_s=30.0),
            tags=["quality", "reflection", "revision"],
            metadata={"workflow_position": "quality_gate"}
        ).model_dump()
        
        for tid, t_raw in all_tasks.items():
            if t_raw.get("status") in ["PLANNED", "READY"]:
                deps = t_raw.get("depends_on", [])
                if current_task_id in deps:
                    updated_task = Task(**t_raw)
                    updated_task.depends_on = [dep if dep != current_task_id else reflection_id for dep in deps]
                    new_tasks[tid] = updated_task.model_dump()
                    
        return {
            "reflection_score": score,
            "quality_status": "REWRITE",
            "reflection_cycles": cycles + 1,
            "writer_revisions": cycles + 1,
            "reflection_feedback": feedback,
            "improvement_log": [f"Cycle {cycles + 1}: Fallback rewrite triggered."],
            "reflection_history": [history_entry],
            "execution_logs": [log_msg, f"[{datetime.now().isoformat()}] [reflection] Error: {str(exc)[:200]}"],
            "tasks": new_tasks,
            "task_status": {**state.get("task_status", {}), "reflection": "completed"},
            "llm_routing_metadata": [router.get_active_config("reflection")],
        }
